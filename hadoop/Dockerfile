FROM apache/hadoop:3.3.6

# Pastas de dados do HDFS pertencentes ao usuário "hadoop": volumes nomeados
# herdam essa propriedade e o NameNode/DataNode conseguem gravar neles.
USER root
RUN mkdir -p /hadoop/dfs/name /hadoop/dfs/data && chown -R hadoop:hadoop /hadoop
USER hadoop
