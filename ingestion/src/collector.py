"""Coletor de publicações do Colegio via Jetstream (WebSocket) para o HDFS.

Fluxo: Jetstream -> parser -> lote em memória -> arquivo JSON Lines no HDFS
(camada Bronze). O cursor só avança depois que o lote foi gravado, e a
reconexão usa esse cursor (com uma pequena janela de segurança).
"""
import argparse
import asyncio
import json
import logging
import random
import signal
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

from .config import Config
from .hdfs_writer import HdfsError, HdfsWriter
from .parser import SkipEvent, parse_event
from .state import CursorStore, RecentSet

log = logging.getLogger("collector")


class StopCollector(Exception):
    """Encerramento normal (limite de registros atingido ou sinal recebido)."""


class FileWriter:
    """Alternativa ao HDFS para gerar amostras locais (--output-file)."""

    def __init__(self, path: str):
        self.path = path

    def write_batch(self, base_dir: str, dt: str, lines: list) -> str:
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        return self.path


class Stats:
    def __init__(self):
        self.counts = {"recebidos": 0, "gravados": 0, "duplicados": 0,
                       "filtrados_idioma": 0, "descartados": 0, "invalidos": 0, "reconexoes": 0}
        self._last_log = time.monotonic()

    def inc(self, name: str, n: int = 1):
        self.counts[name] += n

    def maybe_log(self, every: int = 60):
        if time.monotonic() - self._last_log >= every:
            self._last_log = time.monotonic()
            log.info("Contadores: %s", json.dumps(self.counts))


def build_url(cfg: Config, cursor_us=None) -> str:
    params = {"wantedCollections": cfg.collection}
    if cursor_us:
        params["cursor"] = int(cursor_us)
    return f"{cfg.jetstream_url}?{urlencode(params)}"


def default_connect(url: str):
    """Abre a conexão WebSocket (importação tardia para facilitar os testes)."""
    import websockets
    return websockets.connect(url, ping_interval=20, ping_timeout=20, max_size=2 ** 22)


class Collector:
    def __init__(self, cfg: Config, writer, cursor_store: CursorStore = None, connect=default_connect):
        self.cfg = cfg
        self.writer = writer
        self.cursors = cursor_store
        self.connect = connect
        self.seen = RecentSet(cfg.dedup_cache_size)
        self.stats = Stats()
        self.buffer = []                 # tuplas (dt, linha_json, time_us)
        self.last_flush = time.monotonic()
        self.stop_requested = False
        self.written = 0

    # ---------- processamento de mensagens ----------
    def handle_message(self, message) -> None:
        self.stats.inc("recebidos")
        try:
            event = json.loads(message)
        except (TypeError, ValueError):
            self.stats.inc("invalidos")
            log.warning("Mensagem não é JSON válido; ignorada")
            return
        now = datetime.now(timezone.utc)
        try:
            record = parse_event(event, collected_at=now, keep_raw=self.cfg.keep_raw_event)
        except SkipEvent:
            self.stats.inc("descartados")
            return
        if self.cfg.langs and record["idioma"] not in self.cfg.langs:
            self.stats.inc("filtrados_idioma")
            return
        if not self.seen.add_if_new(record["uri"]):
            self.stats.inc("duplicados")
            return
        self.buffer.append((now.strftime("%Y-%m-%d"), json.dumps(record, ensure_ascii=False),
                            record.get("time_us") or 0))

    def flush_due(self) -> bool:
        if not self.buffer:
            return False
        return (len(self.buffer) >= self.cfg.batch_max_records
                or time.monotonic() - self.last_flush >= self.cfg.batch_max_seconds)

    async def flush(self) -> None:
        """Grava o buffer (um arquivo por data). Em caso de erro mantém o buffer."""
        if not self.buffer:
            self.last_flush = time.monotonic()
            return
        by_dt = {}
        for dt, line, _ in self.buffer:
            by_dt.setdefault(dt, []).append(line)
        max_time_us = max(t for _, _, t in self.buffer)
        total = len(self.buffer)
        for dt, lines in by_dt.items():
            await asyncio.to_thread(self.writer.write_batch, self.cfg.bronze_dir, dt, lines)
        self.buffer = []
        self.last_flush = time.monotonic()
        self.written += total
        self.stats.inc("gravados", total)
        if self.cursors and max_time_us:
            self.cursors.save(max_time_us)
        if self.cfg.max_records and self.written >= self.cfg.max_records:
            raise StopCollector()

    # ---------- laço principal ----------
    def starting_cursor(self):
        saved = self.cursors.load() if self.cursors else None
        if saved:
            cursor = saved - self.cfg.rewind_seconds * 1_000_000
            log.info("Retomando do cursor %s (com %ss de janela de segurança)", saved, self.cfg.rewind_seconds)
            return cursor
        log.info("Sem cursor salvo: iniciando do tempo real")
        return None

    async def _consume(self, ws) -> None:
        timeout = max(1, min(self.cfg.batch_max_seconds, 5))
        while not self.stop_requested:
            try:
                message = await asyncio.wait_for(ws.recv(), timeout=timeout)
            except asyncio.TimeoutError:
                message = None
            if message is not None:
                self.handle_message(message)
            if self.flush_due():
                await self.flush()
            if self.cursors:
                self.cursors.heartbeat()
            self.stats.maybe_log()
        raise StopCollector()

    async def run(self) -> None:
        cursor = self.starting_cursor()
        backoff = 1.0
        while not self.stop_requested:
            url = build_url(self.cfg, cursor)
            log.info("Conectando a %s", url)
            try:
                async with self.connect(url) as ws:
                    backoff = 1.0
                    await self._consume(ws)
            except StopCollector:
                break
            except HdfsError as exc:
                log.error("Falha ao gravar no HDFS (o buffer será mantido): %s", exc)
            except Exception as exc:  # reconexão automática para qualquer falha de rede
                log.warning("Conexão encerrada (%s: %s)", type(exc).__name__, exc)
            self.stats.inc("reconexoes")
            if self.buffer:
                try:
                    await self.flush()
                except StopCollector:
                    break
                except HdfsError as exc:
                    log.error("HDFS indisponível: %s", exc)
            if self.cursors:
                saved = self.cursors.load()
                cursor = (saved - self.cfg.rewind_seconds * 1_000_000) if saved else cursor
            delay = backoff + random.uniform(0, 1)
            log.info("Nova tentativa em %.1fs", delay)
            await asyncio.sleep(delay)
            backoff = min(backoff * 2, 60.0)
        try:
            await self.flush()
        except (StopCollector, HdfsError):
            pass
        log.info("Encerrado. Contadores finais: %s", json.dumps(self.stats.counts))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Coletor Colegio Jetstream -> HDFS (Bronze)")
    ap.add_argument("--max-records", type=int, help="encerra após gravar N registros (padrão: MAX_RECORDS)")
    ap.add_argument("--output-file", help="grava em um arquivo local em vez do HDFS (gerar amostras)")
    args = ap.parse_args(argv)

    cfg = Config.from_env()
    if args.max_records is not None:
        cfg.max_records = args.max_records
    logging.basicConfig(level=cfg.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.output_file:
        writer, cursors = FileWriter(args.output_file), None
    else:
        writer, cursors = HdfsWriter(cfg.webhdfs_url, cfg.hdfs_user), CursorStore(cfg.state_dir)

    collector = Collector(cfg, writer, cursors)
    loop = asyncio.new_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: setattr(collector, "stop_requested", True))
    try:
        loop.run_until_complete(collector.run())
    finally:
        loop.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
