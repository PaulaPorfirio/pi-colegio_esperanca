"""Configuração do coletor, lida exclusivamente de variáveis de ambiente."""
import os
from dataclasses import dataclass, field


def _bool(value: str) -> bool:
    return value.strip().lower() in ("1", "true", "yes", "sim")


def _list(value: str) -> list:
    return [v.strip().lower() for v in value.split(",") if v.strip()]


@dataclass
class Config:
    jetstream_url: str = "wss://jetstream2.us-east.bsky.network/subscribe"
    collection: str = "app.bsky.feed.post"
    langs: list = field(default_factory=list)        # vazio = todos os idiomas
    rewind_seconds: int = 5                           # janela reprocessada ao retomar
    webhdfs_url: str = "http://namenode:9870"
    hdfs_user: str = "hadoop"
    bronze_dir: str = "/data/bronze/colegio/posts"
    batch_max_records: int = 500
    batch_max_seconds: int = 30
    max_records: int = 0                              # 0 = sem limite
    keep_raw_event: bool = True
    state_dir: str = "/state"
    log_level: str = "INFO"
    dedup_cache_size: int = 200_000

    @classmethod
    def from_env(cls, env=None) -> "Config":
        e = os.environ if env is None else env
        d = cls()
        return cls(
            jetstream_url=e.get("COLEGIO_JETSTREAM_URL", d.jetstream_url),
            collection=e.get("COLEGIO_COLLECTION", d.collection),
            langs=_list(e.get("COLEGIO_LANGS", "")),
            rewind_seconds=int(e.get("COLEGIO_REWIND_SECONDS", d.rewind_seconds)),
            webhdfs_url=e.get("HDFS_WEBHDFS_URL", d.webhdfs_url).rstrip("/"),
            hdfs_user=e.get("HDFS_USER", d.hdfs_user),
            bronze_dir=e.get("HDFS_BRONZE_DIR", d.bronze_dir).rstrip("/"),
            batch_max_records=int(e.get("BATCH_MAX_RECORDS", d.batch_max_records)),
            batch_max_seconds=int(e.get("BATCH_MAX_SECONDS", d.batch_max_seconds)),
            max_records=int(e.get("MAX_RECORDS", d.max_records)),
            keep_raw_event=_bool(e.get("KEEP_RAW_EVENT", "true")),
            state_dir=e.get("STATE_DIR", d.state_dir),
            log_level=e.get("LOG_LEVEL", d.log_level).upper(),
            dedup_cache_size=int(e.get("DEDUP_CACHE_SIZE", d.dedup_cache_size)),
        )
