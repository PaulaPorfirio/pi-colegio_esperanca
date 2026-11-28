"""Configuração do Superset: tudo vem de variáveis de ambiente."""
import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

SQLALCHEMY_DATABASE_URI = "postgresql+psycopg2://{u}:{p}@postgres:5432/{d}".format(
    u=os.environ["POSTGRES_USER"],
    p=os.environ["POSTGRES_PASSWORD"],
    d=os.environ.get("SUPERSET_DB", "superset"),
)

ROW_LIMIT = 5000
LANGUAGES = {"pt_BR": {"flag": "br", "name": "Português (Brasil)"}, "en": {"flag": "us", "name": "English"}}
BABEL_DEFAULT_LOCALE = "pt_BR"
