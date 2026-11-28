"""Cliente mínimo de WebHDFS para gravar lotes JSON Lines na camada Bronze.

Cada lote vira um arquivo novo (`part-<data/hora>-<id>.jsonl`) dentro da pasta
`dt=AAAA-MM-DD`. Não usamos append: arquivos novos são mais simples e evitam
problemas de recuperação de pipeline com um único DataNode. O custo é a
geração de muitos arquivos pequenos (o "problema dos small files"), discutido
no README.
"""
import logging
import uuid
from datetime import datetime, timezone

import requests

log = logging.getLogger("hdfs_writer")


class HdfsError(Exception):
    """Falha ao falar com o HDFS (o coletor tenta novamente)."""


class HdfsWriter:
    def __init__(self, base_url: str, user: str = "hadoop", timeout: int = 30, session=None):
        self.base_url = base_url.rstrip("/")
        self.user = user
        self.timeout = timeout
        self.session = session or requests.Session()
        self._known_dirs = set()

    def _url(self, path: str, op: str, **params) -> str:
        query = "&".join([f"op={op}", f"user.name={self.user}"] + [f"{k}={v}" for k, v in params.items()])
        return f"{self.base_url}/webhdfs/v1{path}?{query}"

    def mkdirs(self, path: str) -> None:
        if path in self._known_dirs:
            return
        try:
            r = self.session.put(self._url(path, "MKDIRS"), timeout=self.timeout)
        except requests.RequestException as exc:
            raise HdfsError(f"MKDIRS {path}: {exc}") from exc
        if r.status_code != 200 or not r.json().get("boolean"):
            raise HdfsError(f"MKDIRS {path}: HTTP {r.status_code} {r.text[:200]}")
        self._known_dirs.add(path)

    def create(self, path: str, data: bytes, overwrite: bool = False) -> None:
        """WebHDFS CREATE em duas etapas: NameNode (307) e depois DataNode (201)."""
        url = self._url(path, "CREATE", overwrite=str(overwrite).lower())
        try:
            r1 = self.session.put(url, allow_redirects=False, timeout=self.timeout)
            if r1.status_code != 307 or "Location" not in r1.headers:
                raise HdfsError(f"CREATE {path} (NameNode): HTTP {r1.status_code} {r1.text[:200]}")
            r2 = self.session.put(r1.headers["Location"], data=data, timeout=self.timeout,
                                  headers={"Content-Type": "application/octet-stream"})
        except requests.RequestException as exc:
            raise HdfsError(f"CREATE {path}: {exc}") from exc
        if r2.status_code != 201:
            raise HdfsError(f"CREATE {path} (DataNode): HTTP {r2.status_code} {r2.text[:200]}")

    def write_batch(self, base_dir: str, dt: str, lines: list) -> str:
        """Grava as linhas (já serializadas) em um arquivo novo; devolve o caminho."""
        directory = f"{base_dir}/dt={dt}"
        self.mkdirs(directory)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path = f"{directory}/part-{stamp}-{uuid.uuid4().hex[:8]}.jsonl"
        payload = ("\n".join(lines) + "\n").encode("utf-8")
        self.create(path, payload)
        log.info("Gravado %s (%d registros, %d bytes)", path, len(lines), len(payload))
        return path
