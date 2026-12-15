# access/filter.py — access_filter의 실체 (책 13.9). 9.6절의 항등 함수를 교체한다.
# 원칙: 권한 밖의 것은 모델에게도 보이지 않는다. 그래서 근거 대장에 들어가기 **전에** 거른다.
from __future__ import annotations

DEPENDENT = {"order_id": ["due_date"], "part_id": ["part_class"], "person_id": ["name"]}


def filter_rows(rows: list[dict], principal, graph) -> list[dict]:
    out = []
    for r in rows:
        r = dict(r)
        keys = list(r)
        drop = False
        for i, k in enumerate(keys):
            v = r[k]
            if not isinstance(v, str):
                continue
            n = graph.node(v)
            if n is None or principal.can_see(n):
                continue
            if i == 0:
                drop = True              # 행의 주인공이 보이지 않으면 행 자체를 뺀다
                break
            r[k] = None                  # 곁가지 식별자는 가린다
            for dep in DEPENDENT.get(k, []):
                if dep in r:
                    r[dep] = None
            r["_masked"] = r.get("_masked", 0) + 1
        if not drop:
            out.append(r)
    return out


def filter_chunks(hits, principal, graph):
    return [(ch, s) for ch, s in hits if principal is None or principal.can_see(ch)]
