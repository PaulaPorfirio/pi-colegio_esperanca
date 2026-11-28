FROM apache/superset:3.1.0

# Driver do Trino (dialeto SQLAlchemy "trino://") e driver do PostgreSQL
USER root
RUN pip install --no-cache-dir "trino[sqlalchemy]" psycopg2-binary
USER superset
