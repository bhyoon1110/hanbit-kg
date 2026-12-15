# hanbit-kg

『지식 기반 AI 시스템 설계』의 예제 저장소입니다. 부록 C가 이 저장소의 안내서입니다.

책의 무대인 **한빛메탈**은 특정 기업을 재현하지 않은 가상의 금속 제조기업입니다. 기업명, 설비, 사건, 수치, 조직, 사람은 모두 합성 설정입니다.

관통 질문은 다음과 같습니다.

> 6번 스탠드의 진동 이상은 어떤 제품에 영향을 주었으며, 가능한 원인 후보는 무엇인가?

이 저장소는 그 질문에 1장부터 16장까지의 순서대로 답합니다. 시작은 여섯 시스템의 원천 데이터이고, 끝은 자율성 정책입니다. 각 장의 숫자는 회귀 테스트로 고정되어 있습니다.

## 빠른 시작

```bash
pip install -r requirements.txt
pytest                                # 단위·회귀 테스트 (Neo4j 없이)
python -m queries.run                 # 역량 질문 회귀 — 표 7-3의 51 / 47 / 4 / 12 / 9 / 27 / 3
python -m diagnosis.run               # 표 12-6 — 다섯 원인 후보의 지지·반대 근거
```

Python 3.11 이상이 필요합니다. API 키가 없어도 저장소 전체가 돕니다. 이 경우 언어 모델 자리에는 오프라인 규칙 클라이언트가 들어갑니다. 아래 「모델 연결」을 보십시오.

## 디렉터리와 장

| 디렉터리 | 내용 | 장 |
|---|---|---|
| `ontology/` | `core.yaml`, `events.yaml`, `constraints.yaml`, `documents.yaml`, `org.yaml`, `extensions.yaml`, `modules/`, `transfer/`, `standards/`, `generated/` | 3·4·11·13·14·15장 |
| `cq/` | `cq.yaml` (CQ-01 ~ CQ-11, Q-VENDOR-EARLY-ANOMALY) | 4·7장 |
| `projections/` | `to_owl.py`, `to_shacl.py`, `to_neo4j.py`, `export_rdf.py`, `sparql/` (S-01 ~ S-10) | 3·5장, 부록 C-2 |
| `tools/` | `bootstrap.py`, `check_cq_paths.py`, `bench/hops.py`, Cypher 검사 | 5장 |
| `data/` | 여섯 시스템의 합성 원천(`sources/`)과 생성기, 정답 파일(`truth.yaml`) | 6장, 부록 C-3 |
| `pipeline/` | 별칭 해석기, 대리 식별자 대장, 매핑, 엔터티 해석(규칙·유사도·검토), 보고서 추출, 적재, 검증 | 4·6장 |
| `graph/` | 적재 기록, 메모리 그래프, Neo4j 백엔드 | 5·6장 |
| `queries/` | 역량 질문별 Cypher와 기대 결과, `fragments/`, `candidates/`, 오라클(`oracle.py`) | 7장 |
| `quality/` | 품질 질의, 도출 배치(`PASSED_PART`), 대시보드 정의 | 7장 |
| `llm/` | 게이트웨이, 답변 계약, 근거 대장, 근거 검증기, 프롬프트, 기준선 실험 | 8장 |
| `graphrag/` | 진입점, 라우팅, 문서 우선 확장, 시계열 요약, 컨텍스트 조립·숫자 검증, ①~⑧ 파이프라인 | 9장 |
| `eval/` | 평가 세트와 실행기 | 9장 |
| `agent/` | 스키마 카드, 탐색 모드 검증, 행동 정의·컴파일러, 계획, 제안, 승인·실행, 시나리오 | 10장 |
| `diagnosis/` | 원인 범주, 근거 규칙, 후보 생성, 평가기, 판별 확인, 결과 기록, 평가 실험 | 12장 |
| `access/` | 접근 정책, 주체, 적재 시 범위 계산, 필터, 노출 목록, 누출 테스트 | 13장 |
| `ops/` | 추적 기록, 운영 지표·신선도·데이터 상태·구조 경보, 평가 리포트, 변경 요청·메타 그래프·영향 분석, 운영 스위치, 장애 대응 절차 | 14장 |
| `extend/` | 학습(특징·예측), 인과(가설 명세·검사·층화·실험), 시뮬레이션(스냅숏·어댑터·대역 모델), 결과 귀속 | 15장 |
| `autonomy/` | 자율성 정책(YAML 원본), 실행 관문, 실적 리포트·강등, 환류 | 16장 |

11장의 산업 모듈은 `ontology/modules/steel_hot_rolling/`에 있습니다. 화학 배치 모듈(`chem_batch`)은 뼈대만 있습니다. 완성된 타 산업 모듈은 싣지 않습니다. 그 모듈의 주인은 그 산업의 현업이기 때문입니다.

## 실행 순서

실행 순서는 장 순서와 같습니다.

```bash
python -m tools.project_all           # 명세 → ontology/generated/ (손으로 고치지 않는다)
python -m tools.check_cq_paths        # 역량 질문마다 명세 위의 경로 검사 — 데이터 없이 돈다
python -m data.generate               # 여섯 시스템의 합성 원천 (결정적 — 같은 명령은 같은 파일)
python -m pipeline.load               # 원천 → 그래프 적재 기록, 통계
python -m pipeline.report             # 표 6-3 엔터티 해석 단계별 비율, 표 6-5 보고서 추출
python -m queries.run                 # 역량 질문 회귀 (7.10, 부록 C-4)
python -m quality.metrics             # 품질 질의 (7.8)
python -m eval.run                    # Graph-RAG 평가 — 표 9-5, 9-6
python -m agent.tests.run             # Agent 시나리오 — 표 10-5
python -m diagnosis.eval.run          # 후보 평가 실험 — 표 12-11
python -m access.tests.run            # 누출 시나리오 — 누출률 목표 0
python -m ops.eval.report             # 구조 경보 지표, 데이터 상태, 표 14-4·14-7
python -m ops.change.meta ops/change/requests/CR-2026-031.yaml   # 변경 영향 분석
python -m extend.causal.stratify      # 표 15-1
python -m autonomy.run                # 16.1 — 여덟 달 뒤의 월요일 아침
```

## 3월 9일이 재현되는 숫자

| 장면 | 값 | 어디서 확인하는가 |
|---|---|---|
| 이상 구간 `AI-20260309-07` | 추정 시작 06:41, 첫 관측 06:48(6.2 mm/s), 종료 08:10, 기록 08:11:40 | `data/truth.yaml` |
| 창 안 통과 (CQ-02) | 47 | `queries/CQ-02.yaml` |
| 영향 코일 (CQ-11, 09:00 기준) | 51 = 47 + 경계 4 / 보류 12 · 배정 9 · 미배정 27 · 다음 공정 3 | `queries/CQ-11.yaml` |
| 두께 편차 (CQ-03) | 12 — 표 7-3의 보류 행과 같은 집합 | `tests/test_cq_regression.py` |
| 소급 배정의 함정 | `HR-26-0309-0370`은 09:00 기준 미배정, 저녁 기준 배정 | `queries/CQ-11.at-0900-retro.yaml`, `CQ-11.evening.yaml` |
| 설치 13일째 베어링 (CQ-01) | `PT-SKF-4417`, `WE-20260224-0117`, 305시간 | `queries/CQ-01.yaml` |
| 직전 72시간 사건 (CQ-04) | 04:55 교체(체결 토크 공란), 05:20 재기동, 전날 윤활 필터 점검(`SUPPLIED_BY` 경유) | `queries/CQ-04.yaml` |
| 출하 보류 제안 (10장) | 36 대상, 제외 12(보류 중) + 3(다음 공정), 승인 34 · 거부 2 | `agent/tests/scenarios/2026-03-09-f6-hold.yaml` |
| 원인 후보 (12장) | 조립 편차 유력 · 윤활 가능 · 초기 불량 약화 · 열화 배제 · 소재 약화 | `diagnosis/eval/cases.yaml` |
| 정책 영향 (13장) | 바뀐 조항 넷, 시스템 셋, 절차서 조항 다섯, 계약 둘, 역할 넷 | `queries/Q-POLICY-IMPACT.yaml` |
| 퍼지지 않은 기준 (14장 장면 A) | 7월 8일 이후 L2 경보 설정 4.5 ≠ 관리 기준 4.0 | `ops/metrics/data_state.py` |
| 한 칸 위에 걸린 작업 (14장 장면 B) | 7월 17일 `WE-20260717-0121`이 `FL-01HQX9`(3번 스탠드)에 등록 | `queries/F-WORK-WITH-ANCESTORS.yaml` |
| 교체 후 진동 상승 (표 15-1) | 0.9% / 2.8% / 1.4% / 4.6% | `extend/causal/stratify.py` |
| 11월 9일 (16.1) | 영향 9 + 경계 1, 작업지시 초안 자동 생성·사후 보고, 보류는 승인 대기 | `tests/test_extend_autonomy.py` |

## 그래프 백엔드 둘

운영 그래프 DB는 **Neo4j 5**입니다(5장의 결정). 책의 Cypher는 모두 `queries/`에 있습니다.

같은 질의를 **순수 Python**으로 한 번 더 구현했습니다(`queries/oracle.py`, `graph/memory.py`). 목적은 두 가지입니다. 첫째, Neo4j 없이 회귀 테스트를 돌리기 위해서입니다. 둘째, 기대값을 두 번째 구현으로 확인하기 위해서입니다. 같은 질문을 서로 다른 두 언어로 쓰고, 같은 숫자가 나오는지 봅니다. 둘이 어긋나면 둘 중 하나가 명세를 잘못 읽은 것입니다.

Cypher는 세 겹으로 확인합니다.

1. **구문·의미 검사.** `@neo4j-cypher/language-support`로 모든 질의를 검사합니다. Neo4j 서버가 없어도 됩니다.
   ```bash
   (cd tools/cypher_lint && npm install)
   python -m tools.assemble_cypher out/cypher
   NODE_PATH=tools/cypher_lint/node_modules node tools/cypher_lint/lint.cjs out/cypher/*.cypher
   ```
2. **기대값.** `tests/test_neo4j_parity.py`가 실제 Neo4j에서 같은 기대 결과 파일로 검사합니다.
3. **대조.** 같은 테스트가 Cypher 결과와 오라클 결과의 행 수와 식별자 집합을 비교합니다.

2와 3은 `NEO4J_URI`가 있을 때만 돕니다. GitHub Actions(`.github/workflows/ci.yml`)는 Neo4j 서비스 컨테이너를 띄우고 이 테스트를 모두 돌립니다. 로컬에서 돌리려면 다음과 같이 합니다.

```bash
docker compose up -d
export NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=hanbit-kg
python -m tools.bootstrap
python -m pipeline.load --neo4j --clear
python -m queries.run --neo4j
pytest tests/test_neo4j_parity.py
```

## 모델 연결

모든 모델 호출은 `llm/gateway.py`를 지납니다.

- **기본값(`HANBIT_LLM=offline`)은 오프라인 규칙 클라이언트입니다.** `llm/clients/offline.py`가 같은 입출력 계약을 지키면서 규칙으로 답합니다. 대상 이름 추출, 템플릿 선택, 요약 문장을 주장으로 옮기는 일을 맡습니다. 이 클라이언트로 얻은 평가 숫자는 배관이 맞는지를 보여 줄 뿐이고, 모델의 성능이 아닙니다.
- **실제 모델:**
  ```bash
  pip install anthropic
  export ANTHROPIC_API_KEY=... HANBIT_LLM=anthropic HANBIT_MODEL=claude-sonnet-5-5
  ```
  다른 공급자를 쓰려면 `llm/clients/`에 `complete()` 하나를 구현하면 됩니다.

개수와 식별자는 어느 경우에도 모델이 만들지 않습니다. 개수는 코드가 셉니다(`graphrag/assemble/context.py`). 식별자와 숫자는 근거 대장에 있는 것만 통과합니다(`llm/verify.py`, `graphrag/assemble/numbers.py`).

## 부록 C-5 — 실험 재현

| 표 | 내용 | 실행 명령 | 오프라인에서 |
|---|---|---|---|
| 5-1 | 홉 수별 응답 시간 | `python -m tools.bench.hops [--neo4j]` | 메모리 그래프 값. 표에는 Neo4j 값을 싣습니다 |
| 6-3, 6-5 | 엔터티 해석 단계별 비율, 문서 추출 | `python -m pipeline.report` | 그대로 |
| 8-4 | 기준선 실험 (A~D) | `python -m llm.baseline.run --repeat 5 [--neo4j]` | 배관 확인용. C는 `--neo4j`가 필요합니다 |
| 9-4, 9-5, 9-6 | 컨텍스트 형식, 단계별 평가, 지연 | `python -m eval.run` | 배관 확인용 |
| 10-5 | Agent 평가 | `python -m agent.tests.run` | 그대로 (실행은 MES 대역) |
| 12-11 | 후보 평가 실험 | `python -m diagnosis.eval.run` | 그대로 (모델을 쓰지 않음) |
| 14-4, 14-7 | ROI 틀, 운영 지표 | `python -m ops.eval.report` | 운영 로그 생성기 값. 셀 수 없는 칸은 "운영 기록 필요"로 남깁니다 |

책에 확정 값을 적을 때는 다음을 함께 기록합니다: 모델 식별자, 실행 일자, 반복 횟수, 하드웨어, 각 표의 실제 값.

## 책과 다른 점

저장소가 책의 코드 조각과 다르게 구현한 곳입니다. 실행하면서 필요해진 것이고, 다음 판에서 본문에 반영할 후보입니다.

- **대리 식별자 대장**: `pipeline/ids/fl.sqlite` 대신 검토하기 쉬운 CSV(`fl_registry.csv`)를 씁니다.
- **별칭 해석기**: 같은 대상을 가리키는 중복 행은 하나로 봅니다. 모호함은 대상이 둘 이상일 때로 정의합니다(`pipeline/alias.py`).
- **진입점 확정의 `equipment` 힌트**: `FunctionalLocation`으로 고정하지 않습니다. `FM_UNIT_6`, `L2_R6_DS_VIB`도 설비 이름처럼 쓰이기 때문입니다. 모호하면 되묻습니다.
- **CQ-11 2단계**: Neo4j `duration`에 소수 초를 넣지 않고 밀리초로 넣습니다.
- **CQ-01 사용 시간**: `duration.between(...).hours`는 일(day) 성분을 빼므로 `duration.inSeconds(...).hours`를 씁니다.
- **구간 매개변수 이름**: `$from`/`$to` 대신 `$windowFrom`/`$windowTo`를 씁니다.
- **조항 짝 맞추기**: 추가·삭제된 조항은 반대편 판본에 자리표시 조항을 두어 `REVISES`로 잇습니다. 그래서 `부칙 2`(추가)가 정책 영향 질의에 나옵니다.
- **정책 영향 질의**: 개정된 정책 자신의 다른 조항은 "영향받는 절차서 조항"에서 뺍니다.
- **교정 이력**: CQ-07을 위해 `Calibration` 사건 종류를 더했습니다.
- **후보 상태**: 지지 근거 없이 반대 근거만 있는 후보는 `weakened`로 둡니다. 표 12-6의 상류 소재 조건이 이 경우입니다.
- **결과 귀속(15.5)**: `extend/outcome_attribution.py`를 적용하면 3월 9일 오후의 두 조치가 공동 귀속으로 표시됩니다. 그러면 R-HIST-01과 R-OUT-01이 이 결과를 개별 효과로 세지 않습니다.

## 합성 데이터

`data/sources/`에는 여섯 시스템이 저마다의 식별자와 어휘로 기록한 원천이 들어 있습니다. 설비관리(CMMS), 제어(PLC), 시계열(HISTORIAN), 생산관리(MES), 품질(QMS), 문서(DMS)이고, 여기에 조직·운영·확장 데이터가 더해집니다. 그래프는 `pipeline/`이 이 원천을 읽어 만듭니다. 생성기는 고정 시드로 결정적으로 동작합니다. CI는 생성 결과가 커밋된 원천과 같은지 확인합니다. 자세한 명세는 부록 C-3과 `data/generate.py`의 주석에 있습니다.
