"""그래프 계층. 같은 적재 기록을 두 곳에 쓸 수 있다.

- graph.memory.InMemoryGraph — 순수 Python. Neo4j 없이 회귀 테스트를 돌린다(queries/oracle.py).
- graph.neo4j_backend         — 운영 그래프 DB (Neo4j 5). queries/*.cypher가 여기서 돈다.
"""
from graph.model import Node, Edge, GraphRecords  # noqa: F401
