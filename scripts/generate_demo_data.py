#!/usr/bin/env python3
"""Gera a base de DEMONSTRAÇÃO (dados SINTÉTICOS) em data/sample/dt=AAAA-MM-DD/.

Os registros têm o mesmo formato da camada Bronze, mas `origem` = "demonstracao",
DIDs com prefixo "did:plc:demo" e textos marcados com "[DEMONSTRAÇÃO]". NÃO são
publicações reais do Bluesky. Alguns registros são inválidos ou duplicados de
propósito, para que a limpeza do Silver tenha o que fazer.

Uso: python3 scripts/generate_demo_data.py
"""
import json
import os
import random
from datetime import datetime, timedelta, timezone

random.seed(42)
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "sample")
DAYS = [datetime(2025, 1, 13, tzinfo=timezone.utc) + timedelta(days=i) for i in range(7)]
LANGS = ["pt"] * 6 + ["en"] * 3 + ["es", "ja"]
TAGS = ["bigdata", "python", "hadoop", "hive", "dados", "ia", "bluesky", "educacao", "tecnologia", "musica", "futebol", "cinema"]
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 2, 3, 5, 6, 6, 6, 7, 7, 6, 6, 6, 7, 8, 9, 10, 9, 7, 4, 2]
AUTHORS = [f"did:plc:demo{n:04d}" for n in range(60)]
AUTHOR_WEIGHTS = [max(1, 30 - n) for n in range(60)]


def record(day, n):
    hour = random.choices(range(24), HOUR_WEIGHTS)[0]
    created = day + timedelta(hours=hour, minutes=random.randint(0, 59), seconds=random.randint(0, 59))
    collected = created + timedelta(seconds=random.randint(1, 20))
    did = random.choices(AUTHORS, AUTHOR_WEIGHTS)[0]
    tags = random.sample(TAGS, random.choice([0, 0, 1, 1, 2, 3]))
    lang = random.choice(LANGS)
    rkey = f"demo{day:%m%d}{n:04d}"
    return {
        "uri": f"at://{did}/app.bsky.feed.post/{rkey}", "did": did, "rkey": rkey,
        "texto": "[DEMONSTRAÇÃO] publicação sintética " + " ".join("#" + t for t in tags),
        "criado_em": created.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "idioma": lang, "idiomas": [lang],
        "hashtags": tags, "tipo_evento": "commit.create",
        "time_us": int(created.timestamp() * 1_000_000),
        "coletado_em": collected.strftime("%Y-%m-%dT%H:%M:%S.000000Z"), "origem": "demonstracao",
    }


def main():
    total = invalid = dup = 0
    for day in DAYS:
        recs = [record(day, n) for n in range(random.randint(45, 75))]
        extra = []
        if day == DAYS[1]:                                   # inválidos: texto vazio e data fora do intervalo
            bad = dict(recs[0], rkey="demo-invalido-1", texto="  ")
            bad["uri"] = bad["uri"].replace(recs[0]["rkey"], "demo-invalido-1")
            old = dict(recs[1], rkey="demo-invalido-2", criado_em="1999-01-01T00:00:00.000Z")
            old["uri"] = old["uri"].replace(recs[1]["rkey"], "demo-invalido-2")
            extra += [bad, old]; invalid += 2
        if day == DAYS[2]:                                   # duplicatas (mesma URI)
            extra += [dict(recs[0]), dict(recs[1]), dict(recs[2])]; dup += 3
        recs += extra
        folder = os.path.join(OUT, f"dt={day:%Y-%m-%d}")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "part-demo-0001.jsonl"), "w", encoding="utf-8") as fh:
            for r in recs:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        total += len(recs)
    print(f"{total} registros gravados ({invalid} inválidos e {dup} duplicados de propósito).")


if __name__ == "__main__":
    main()
