import unittest
from datetime import datetime, timezone

from src.parser import SkipEvent, extract_hashtags, normalize_tag, parse_event, primary_language

EVENT = {
    "did": "did:plc:abc123", "time_us": 1731000000000000, "kind": "commit",
    "commit": {
        "rev": "r1", "operation": "create", "collection": "app.bsky.feed.post", "rkey": "3kxyz",
        "record": {
            "$type": "app.bsky.feed.post", "text": "Olá #Mundo e #Big_Data!",
            "createdAt": "2024-11-07T18:40:00.123Z", "langs": ["pt-BR", "en"],
            "facets": [{"features": [{"$type": "app.bsky.richtext.facet#tag", "tag": "Mundo"},
                                     {"$type": "app.bsky.richtext.facet#link", "uri": "https://x"}]},
                       {"features": [{"$type": "app.bsky.richtext.facet#tag", "tag": "Big_Data"}]}],
            "tags": ["mundo", "#Extra"],
        },
        "cid": "bafy",
    },
}
NOW = datetime(2026, 11, 17, 12, 0, 0, tzinfo=timezone.utc)


class ParserTests(unittest.TestCase):
    def test_post_valido(self):
        r = parse_event(EVENT, collected_at=NOW)
        self.assertEqual(r["uri"], "at://did:plc:abc123/app.bsky.feed.post/3kxyz")
        self.assertEqual(r["did"], "did:plc:abc123")
        self.assertEqual(r["texto"], "Olá #Mundo e #Big_Data!")
        self.assertEqual(r["criado_em"], "2024-11-07T18:40:00.123Z")
        self.assertEqual(r["idioma"], "pt")
        self.assertEqual(r["hashtags"], ["mundo", "big_data", "extra"])
        self.assertEqual(r["tipo_evento"], "commit.create")
        self.assertEqual(r["coletado_em"], "2026-11-17T12:00:00.000000Z")
        self.assertEqual(r["origem"], "real")
        self.assertEqual(r["evento_original"], EVENT)

    def test_sem_evento_original(self):
        self.assertNotIn("evento_original", parse_event(EVENT, collected_at=NOW, keep_raw=False))

    def test_descartes(self):
        casos = {
            "nao_e_commit": {**EVENT, "kind": "identity"},
            "nao_e_create": {**EVENT, "commit": {**EVENT["commit"], "operation": "delete"}},
            "outra_colecao": {**EVENT, "commit": {**EVENT["commit"], "collection": "app.bsky.feed.like"}},
            "campos_ausentes": {**EVENT, "did": None},
        }
        for motivo, ev in casos.items():
            with self.subTest(motivo):
                with self.assertRaises(SkipEvent) as ctx:
                    parse_event(ev)
                self.assertEqual(ctx.exception.reason, motivo)

    def test_post_sem_idioma_nem_hashtag(self):
        ev = {**EVENT, "commit": {**EVENT["commit"], "record": {"text": "oi", "createdAt": "2024-01-01T00:00:00Z"}}}
        r = parse_event(ev, collected_at=NOW)
        self.assertEqual(r["idioma"], "")
        self.assertEqual(r["hashtags"], [])

    def test_auxiliares(self):
        self.assertEqual(normalize_tag("#Atenção!"), "atenção")
        self.assertEqual(normalize_tag(None), "")
        self.assertEqual(primary_language(["EN-us"]), "en")
        self.assertEqual(primary_language(None), "")
        self.assertEqual(extract_hashtags({}), [])


if __name__ == "__main__":
    unittest.main()
