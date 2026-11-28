"""Interpretação dos eventos do Jetstream (Bluesky).

Cada mensagem do Jetstream é um JSON. Para publicações novas o formato é:

    {"did": "...", "time_us": 1700000000000000, "kind": "commit",
     "commit": {"operation": "create", "collection": "app.bsky.feed.post",
                "rkey": "...", "record": {"text": "...", "createdAt": "...",
                "langs": ["pt"], "facets": [...], "tags": [...]}}}
"""
from datetime import datetime, timezone

POST_COLLECTION = "app.bsky.feed.post"
MAX_HASHTAGS = 20


class SkipEvent(Exception):
    """Evento descartado de propósito (não é um erro); `reason` explica o motivo."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def normalize_tag(tag) -> str:
    """Minúsculas, sem '#', apenas letras/dígitos/'_' (mantém acentos)."""
    if not isinstance(tag, str):
        return ""
    tag = tag.strip().lstrip("#").casefold()
    return "".join(ch for ch in tag if ch.isalnum() or ch == "_")


def extract_hashtags(record: dict) -> list:
    """Hashtags vindas das facets (#tag) e do campo opcional `tags`, sem repetição."""
    found = []
    for facet in record.get("facets") or []:
        if not isinstance(facet, dict):
            continue
        for feature in facet.get("features") or []:
            if isinstance(feature, dict) and str(feature.get("$type", "")).endswith("#tag"):
                found.append(feature.get("tag"))
    found.extend(record.get("tags") or [])
    result = []
    for raw in found:
        tag = normalize_tag(raw)
        if tag and tag not in result:
            result.append(tag)
    return result[:MAX_HASHTAGS]


def primary_language(langs) -> str:
    """Idioma principal ('pt' para 'pt-BR'); vazio quando não informado."""
    if isinstance(langs, list) and langs and isinstance(langs[0], str):
        return langs[0].strip().lower().split("-")[0]
    return ""


def parse_event(event: dict, collected_at: datetime = None, origem: str = "real",
                keep_raw: bool = True) -> dict:
    """Converte um evento do Jetstream em um registro plano da camada Bronze.

    Levanta SkipEvent para eventos que não são criação de publicação.
    """
    if not isinstance(event, dict):
        raise SkipEvent("evento_invalido")
    if event.get("kind") != "commit":
        raise SkipEvent("nao_e_commit")
    commit = event.get("commit")
    if not isinstance(commit, dict):
        raise SkipEvent("sem_commit")
    if commit.get("operation") != "create":
        raise SkipEvent("nao_e_create")
    if commit.get("collection") != POST_COLLECTION:
        raise SkipEvent("outra_colecao")
    record = commit.get("record")
    did = event.get("did")
    rkey = commit.get("rkey")
    if not isinstance(record, dict) or not did or not rkey:
        raise SkipEvent("campos_ausentes")

    collected_at = collected_at or datetime.now(timezone.utc)
    langs = record.get("langs") if isinstance(record.get("langs"), list) else []
    out = {
        "uri": f"at://{did}/{POST_COLLECTION}/{rkey}",
        "did": did,
        "rkey": rkey,
        "texto": record.get("text"),
        "criado_em": record.get("createdAt"),   # valor original, validado no Silver (Hive)
        "idioma": primary_language(langs),
        "idiomas": langs,
        "hashtags": extract_hashtags(record),
        "tipo_evento": "commit.create",
        "time_us": event.get("time_us"),
        "coletado_em": collected_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "origem": origem,
    }
    if keep_raw:
        out["evento_original"] = event
    return out
