import asyncio
import json
import os
import tempfile
import unittest

from src.collector import Collector, build_url
from src.config import Config
from src.hdfs_writer import HdfsError
from src.state import CursorStore, RecentSet


def post(rkey, lang="pt", time_us=1731000000000000, tag="teste"):
    return json.dumps({"did": "did:plc:a", "time_us": time_us, "kind": "commit", "commit": {
        "operation": "create", "collection": "app.bsky.feed.post", "rkey": rkey,
        "record": {"text": f"post {rkey} #{tag}", "createdAt": "2024-11-07T18:40:00Z", "langs": [lang],
                   "facets": [{"features": [{"$type": "app.bsky.richtext.facet#tag", "tag": tag}]}]}}})


class FakeWriter:
    def __init__(self, fail_times=0):
        self.batches, self.fail_times = [], fail_times

    def write_batch(self, base_dir, dt, lines):
        if self.fail_times:
            self.fail_times -= 1
            raise HdfsError("indisponível")
        self.batches.append((base_dir, dt, lines))
        return "/fake"


class FakeSocket:
    """Entrega as mensagens e, no fim, simula queda de rede."""

    def __init__(self, messages):
        self.messages = list(messages)

    async def recv(self):
        if self.messages:
            return self.messages.pop(0)
        raise ConnectionError("queda simulada")


class FakeConnect:
    def __init__(self, sockets):
        self.sockets, self.urls = list(sockets), []

    def __call__(self, url):
        self.urls.append(url)
        sock = self.sockets.pop(0) if self.sockets else FakeSocket([])
        outer = self

        class Ctx:
            async def __aenter__(self_inner):
                return sock

            async def __aexit__(self_inner, *a):
                return False
        return Ctx()


def cfg(**kw):
    base = dict(batch_max_records=2, batch_max_seconds=30, max_records=0, rewind_seconds=5)
    base.update(kw)
    return Config(**base)


class CollectorTests(unittest.TestCase):
    def run_collector(self, c):
        asyncio.run(asyncio.wait_for(c.run(), timeout=20))

    def test_grava_lotes_filtra_idioma_e_duplicados(self):
        msgs = [post("1"), post("1"), post("2", lang="en"), post("3"), "isto nao e json",
                json.dumps({"kind": "identity"}), post("4")]
        writer = FakeWriter()
        c = Collector(cfg(langs=["pt"], max_records=3), writer, None, FakeConnect([FakeSocket(msgs)]))
        self.run_collector(c)
        lines = [json.loads(l) for _, _, ls in writer.batches for l in ls]
        self.assertEqual([r["rkey"] for r in lines], ["1", "3", "4"])
        self.assertEqual(c.stats.counts["duplicados"], 1)
        self.assertEqual(c.stats.counts["filtrados_idioma"], 1)
        self.assertEqual(c.stats.counts["invalidos"], 1)
        self.assertEqual(c.stats.counts["descartados"], 1)
        self.assertEqual(lines[0]["hashtags"], ["teste"])

    def test_reconexao_usa_cursor_salvo(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = CursorStore(tmp)
            writer = FakeWriter()
            conn = FakeConnect([FakeSocket([post("1", time_us=10_000_000_000), post("2", time_us=20_000_000_000)]),
                                FakeSocket([post("3", time_us=30_000_000_000)])])
            c = Collector(cfg(max_records=3), writer, store, conn)
            c.stats  # noqa
            import src.collector as mod
            original = mod.asyncio.sleep

            async def fast_sleep(_):
                await original(0)
            mod.asyncio.sleep = fast_sleep
            try:
                self.run_collector(c)
            finally:
                mod.asyncio.sleep = original
            self.assertEqual(len(conn.urls), 2)
            self.assertNotIn("cursor=", conn.urls[0])
            self.assertIn("cursor=19995000000", conn.urls[1])   # 20_000_000_000 µs - 5 s
            self.assertEqual(store.load(), 30_000_000_000)

    def test_falha_do_hdfs_mantem_buffer(self):
        writer = FakeWriter(fail_times=1)
        conn = FakeConnect([FakeSocket([post("1"), post("2")]), FakeSocket([])])
        c = Collector(cfg(max_records=2), writer, None, conn)
        import src.collector as mod
        original = mod.asyncio.sleep

        async def fast_sleep(_):
            await original(0)
        mod.asyncio.sleep = fast_sleep
        try:
            self.run_collector(c)
        finally:
            mod.asyncio.sleep = original
        total = sum(len(ls) for _, _, ls in writer.batches)
        self.assertEqual(total, 2)

    def test_url_e_estado(self):
        self.assertIn("wantedCollections=app.bsky.feed.post", build_url(Config()))
        self.assertIn("cursor=123", build_url(Config(), 123))
        s = RecentSet(2)
        self.assertTrue(s.add_if_new("a"))
        self.assertFalse(s.add_if_new("a"))
        s.add_if_new("b"); s.add_if_new("c")
        self.assertTrue(s.add_if_new("a"))   # "a" saiu do cache LRU

    def test_config_from_env(self):
        c = Config.from_env({"COLEGIO_LANGS": "PT, en", "BATCH_MAX_RECORDS": "10", "KEEP_RAW_EVENT": "false"})
        self.assertEqual(c.langs, ["pt", "en"])
        self.assertEqual(c.batch_max_records, 10)
        self.assertFalse(c.keep_raw_event)


if __name__ == "__main__":
    unittest.main()
