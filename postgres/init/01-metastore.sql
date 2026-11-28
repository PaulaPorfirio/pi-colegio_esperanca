-- Banco do Hive Metastore (o banco do Superset é criado pela imagem via POSTGRES_DB).
-- Executado apenas na primeira inicialização do volume do PostgreSQL.
CREATE DATABASE metastore;
