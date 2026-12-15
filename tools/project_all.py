"""명세에서 모든 투영을 다시 생성한다. CI는 생성 결과가 커밋본과 같은지 검사한다."""
from projections import to_neo4j, to_owl, to_shacl

if __name__ == "__main__":
    for m in (to_neo4j, to_owl, to_shacl):
        m.main()
