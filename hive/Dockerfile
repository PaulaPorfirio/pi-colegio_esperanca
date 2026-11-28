FROM apache/hive:3.1.3

# Driver JDBC do PostgreSQL para o Hive Metastore.
# A imagem base traz um driver antigo (sem suporte a SCRAM-SHA-256, padrão do
# PostgreSQL 15); ele é removido para que apenas o driver novo seja carregado.
USER root
RUN rm -f /opt/hive/lib/postgresql-*.jar /opt/hive/lib/postgresql.jar
ADD https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.3/postgresql-42.7.3.jar /opt/hive/lib/postgresql-42.7.3.jar
RUN chmod 644 /opt/hive/lib/postgresql-42.7.3.jar
USER hive