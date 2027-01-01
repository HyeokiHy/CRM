# B2B CRM Quality Engineering Portfolio

[![CRM test suite](https://github.com/HyeokiHy/CRM/actions/workflows/test.yml/badge.svg?branch=master)](https://github.com/HyeokiHy/CRM/actions/workflows/test.yml?query=branch%3Amaster)

**[Allure Test Report 보기](https://hyeokihy.github.io/CRM/)**

업무 규칙이 있는 B2B CRM을 만들고, 코드가 바뀌면 **영향받는 업무와 테스트를 찾아 자동으로 검증**하는 QA Engineering 포트폴리오입니다. Spring Boot 앱을 pytest + Playwright로 검증하고, GitHub Actions, Allure Report, Docker Compose로 결과를 재현할 수 있게 구성했습니다.

- **영업기회 관리:** 단계 이동 규칙, 수량별 단가 견적, 제품군·금액별 승인, 주문과 알림
- **권한과 보안:** 직급과 팀에 따른 권한, 다른 팀의 고객 정보와 금액 가리기, 로그인 세션, CSRF 방어, 비밀번호 해시, 파일 형식 검사
- **변경 영향 테스트:** PR마다 바뀐 코드와 연결된 테스트를 실행하고 결과를 댓글로 표시

## CRM 연결 지도

![주문 전환과 연결된 API, 서비스, 규칙, 객체, 테스트를 보여주는 지도](docs/images/impact-map.png)

"이 코드를 고치면 어떤 업무가 영향을 받을까?"에 답하기 위해 만든 도구입니다. 업무 프로세스 → API → 서비스 → 규칙 → 객체의 연결을 보여주고, 항목마다 실제로 실행하는 테스트를 표시합니다.

1. JDK 컴파일러로 소스를 해석해 호출 관계를 뽑습니다.
2. 전체 테스트를 실행하면서 테스트마다 실행된 코드 줄을 기록합니다.
3. PR에서 바뀐 줄과 이어진 테스트를 골라 실행하고, 결과를 [PR 댓글](https://github.com/HyeokiHy/CRM/pull/23)로 남깁니다. 전체 테스트도 따로 실행합니다.

공통 코드를 바꾸면 전체 테스트가 선택될 수 있습니다. 사용법과 동작 방식은 [`impact-map/README.md`](impact-map/README.md)에 있습니다.

## 다른 팀의 고객 정보 가리기

![영업사원 화면에서 다른 팀 영업기회의 고객사와 금액이 가려진 보드](docs/images/masked-board.png)

영업사원에게는 다른 팀의 고객 정보와 금액이 가려집니다. 화면에서만 숨기지 않고 서버가 값을 보내지 않으며, 검색, 견적, 첨부 파일로도 볼 수 없는지 테스트로 확인합니다.

## 만든 방식

CRM의 기본 기능과 초기 테스트 환경을 만든 뒤(PR #1~#11), 견적, 권한, 보안 기능과 연결 지도는 [Claude Code](https://claude.com/claude-code)와 함께 확장했습니다(PR #12부터). 확장 작업에서 저는 요구사항, 업무 규칙, 승인 기준, 권한 정책을 정하고 PR을 확인해 병합했으며, 코드와 테스트는 AI가 작성했습니다. 변경 이유와 검증 결과는 각 [PR](https://github.com/HyeokiHy/CRM/pulls?q=is%3Apr+is%3Amerged)에 있습니다.

## What This Project Demonstrates

- **변경 영향 분석**: 테스트별 실행 기록으로 변경과 연결된 테스트를 선택하고 PR에 표시
- **Business Rule 기반 Test Analysis & Design**: CRM Stage Transition 조건과 실패 위험을 테스트 시나리오로 연결
- **Playwright UI E2E Automation**: 브라우저 입력 Validation, 사용자 흐름, 화면의 최종 상태를 검증
- **REST API Automation**: Playwright `APIRequestContext`로 CRUD contract, 이동 규칙, 견적과 승인, 권한, 보안을 직접 검증
- **Positive / Negative & Authorization Testing**: 거부 응답뿐 아니라 상태 불변, 허용 사용자, 변경된 probability까지 확인
- **Independent Test Data**: UUID가 포함된 company name을 생성하고 fixture가 만든 Deal은 테스트가 끝나면 정리
- **보안 회귀 테스트**: 로그인 없는 요청, CSRF, SQL 입력, 비밀번호 추측, 위험한 파일을 거부하는지 검증하고 라이브러리 취약점을 CI에서 검사
- **Continuous Regression & Reproducibility**: GitHub Actions/Allure와 Docker Compose 기반 실행 환경 제공

## Quality Engineering Approach

이 프로젝트의 핵심 품질 위험은 Deal이 필요한 정보나 권한 없이 진행되는 것과, 볼 수 없어야 할 정보가 드러나는 것입니다. `DealService`는 현재 Stage와 목표 Stage의 조합에 따라 Business Rule을 적용하고, 테스트는 HTTP 응답과 보드 상태를 함께 확인합니다.

| 품질 위험 | 구현된 규칙 | 검증 방식 |
| --- | --- | --- |
| 불완전한 고객정보로 영업 진행 | Registration → Access에 Company, Contact, 양수 Value 필요 | UI/API negative test에서 `400`과 Stage 불변 확인 |
| 실행 정보 없이 입찰 판단 | Access → Go - No Go에 Location과 Expected Items 필요 | 각 누락 필드를 parameterize하여 거부와 상태 불변 확인 |
| 승인 권한 우회 | Go - No Go → Award는 Admin만 허용 | 일반 사용자 `403` 후 Admin 성공과 probability `75` 확인 |
| 타인의 Deal 종료 | 종료는 Owner 또는 Admin만 허용 | 같은 팀, PM, C레벨도 `403`, Owner와 Admin 성공 확인 |
| 근거 없는 수주, 주문이 있는 실주 | 수주는 주문이 있는 Award만, 실주는 주문이 없는 Deal만 허용. 실주는 이유 필수 | 조건마다 거부와 상태 불변, 주문과 실주를 동시에 보내도 하나만 성공 |
| 타인의 종료된 Deal 되돌리기 | 종료 직전 단계로 되돌리기는 Owner 또는 Admin만 허용 | 다른 사용자 `403`과 Closed 유지, Owner와 Admin 성공 확인 |
| 수정 화면으로 이동 규칙 우회 | 수정 API는 Stage 변경을 거부하고 수정 화면의 Stage는 잠김 | API `400`과 값 불변, 화면 잠금 확인 |
| 타인의 Deal 수정·삭제 | 수정과 삭제는 Owner 또는 Admin만 허용 | 다른 사용자 `403`, 로그인 실패 `401`과 값 불변 확인 |
| 필요한 절차 없이 중간 단계에서 시작 | 새 Deal은 Registration에서 생성. 재주문이거나 PM 이상이면 Access까지 허용 | 다른 단계 생성 `400`과 미저장 확인 |
| 잘못된 생성/수정 입력 | DTO Bean Validation과 HTML required/min/max 적용 | UI 필수값 차단 및 API 응답/상태 assertion |

UI E2E는 실제 브라우저 입력, dialog, card 이동처럼 사용자에게 보이는 동작을 담당합니다. API test는 UI 흐름을 반복하기보다 status code, response body, CRUD lifecycle, service validation을 REST 경계에서 빠르게 확인합니다. Negative scenario에서는 오류 메시지만 보지 않고 기존 Stage가 유지되는지도 확인하며, 권한 시나리오는 거부와 허용 경로를 한 흐름에서 검증합니다.

테스트 데이터는 `newDeal()`이 UUID suffix를 붙여 생성하므로 다른 테스트의 card를 잘못 선택할 가능성을 줄입니다. fixture로 만든 Deal은 테스트가 끝나면 지우지만, 화면에서 만들었거나 견적이 있는 Deal은 실행 중인 DB에 남습니다. 기본 H2는 애플리케이션 종료 시 초기화되며, persistent DB의 병렬 실행을 위한 별도 reset 전략은 아직 없습니다.

## Automated Test Coverage

| Scenario | Layer | Quality Risk |
| --- | --- | --- |
| 5개 Stage column과 seed Deal dialog 표시 | UI Smoke | 핵심 화면 또는 초기 데이터 로딩 실패 |
| Company, Contact, Owner, Next Action 필수값 및 정상 생성 | UI E2E | 브라우저 Validation 우회, 생성 결과 미표시 |
| Registration → Access: Value `0` 거부 | UI E2E | 예산 없는 Deal의 잘못된 진행 |
| Access → Go - No Go: Location/Items 각각 누락 | UI E2E | 필수 실행 정보가 없는 상태 전환 |
| Go - No Go → Award: 일반 사용자 거부, Admin 허용 | UI E2E | 관리자 승인 우회 |
| 수주·실주 종료: 단계와 주문 조건, 실주 이유, 권한, 동시 요청 | REST API, UI E2E | 잘못된 수주율, 소유권 없는 사용자에 의한 종료 |
| Closed 되돌리기: 다른 사용자 거부, Owner와 Admin 허용 | REST API | 소유권 없는 사용자의 종료 취소 |
| 수정으로 Stage 변경 거부 | REST API, UI E2E | 이동 규칙 우회 |
| 이동 거부 시 이유 표시 | UI E2E | 사용자가 거부 원인을 알 수 없음 |
| 수정·삭제: 다른 사용자 거부, Owner와 Admin 허용 | REST API, UI E2E | 소유권 없는 사용자의 변경 |
| Access 생성 조건과 그 이후 단계의 생성 거부 | REST API, UI E2E | 이동 규칙 우회 |
| Deal 생성 → 조회 → 수정 → 삭제 → `404` | REST API | CRUD contract와 resource lifecycle 회귀 |
| Registration 이동 API의 양수 Value 규칙 | REST API | service validation과 상태 불변 회귀 |
| 견적 수량 구간별 단가, 같은 제품 합산, 수량 범위 | REST API / UI E2E | 잘못된 견적 금액 |
| 견적 작성·주문 권한, 제품군 팀 승인, 금액별 직급 승인 | REST API / UI E2E | 권한 없는 견적과 주문 |
| 테스트 승인 키 (추측, 다른 견적·제품군, 재발급 전 키 거부) | REST API / UI E2E | 승인 없는 주문 |
| 변경 이력의 기록, 열람 범위, 수정 불가 | REST API / UI E2E | 누가 바꿨는지 확인 불가, 이력으로 다른 팀 정보 노출 |
| 화면별 WCAG 자동 검사(PC, 모바일), 키보드 조작, 화면 낭독기 안내 | UI E2E (axe-core) | 마우스 없이 쓸 수 없는 화면, 읽을 수 없는 글자 |
| 팀별 매출, 수주율과 실주 이유, 단계별 전환율, 승인 대기 건수, 볼 수 없는 Deal 제외 | REST API / UI E2E | 잘못된 실적, 합계로 다른 팀의 금액 노출 |
| 첨부 파일 형식·크기·권한 | REST API / UI E2E | 위험한 파일 저장, 권한 없는 변경 |
| 비밀번호 변경·초기화, 고객 정보와 금액 가리기 | REST API / UI E2E | 계정 탈취, 다른 팀의 고객 정보 노출 |
| 고객사별 정보와 이력, 이름 변경과 합치기, 다른 팀 고객사 숨김 | REST API / UI E2E | 재주문 판단 오류, 고객 정보 노출 |
| 로그인 없는 요청, CSRF, 세션 교체와 종료 | REST API / UI E2E | 인증 우회, 세션 탈취 |
| SQL 입력, 반복 로그인 실패, 동시 시도 | REST API | 데이터 유출, 비밀번호 추측 |
| 주문 확정 시 담당자 알림, 거부된 주문은 알림 없음 | REST API / UI E2E | 알림 누락과 중복 |
| 예전 버전으로 만든 DB를 새 버전으로 올리기, 코드와 DB 구조 비교 | DB upgrade | 업데이트 후 데이터 유실, 앱 시작 실패 |
| 거래 5,000건일 때의 응답 시간과 SQL 수, 보드 열기 | Performance | 데이터가 쌓일수록 느려지는 화면 |
| 주문 전환과 중복 주문 거부, 견적이 있는 Deal 삭제 거부 | REST API / UI E2E | 중복 주문, 주문 이력 유실 |

상세 시나리오와 Business Rule mapping은 [`playwright/tests/README.md`](playwright/tests/README.md)에서 확인할 수 있습니다.

## Automation Architecture

```text
playwright/tests/
├── api/            # 영업기회, 견적, 권한, 보안의 REST contract와 상태 검증
├── data/           # UUID 기반 test data, 로그인 세션, 견적·주문 helper
├── pages/          # 보드, dialog, 로그인 화면의 locator와 조작
├── conftest.py     # base URL, 사용자별 로그인 세션, Deal 생성과 정리 fixture
└── test_*.py       # 화면에서 진행하는 업무 흐름
```

Page Object는 반복되는 locator와 UI interaction을 캡슐화하고, 각 test는 Business Behavior와 assertion을 소유합니다. API는 Playwright의 `APIRequestContext`를 사용하고, 사용자마다 한 번 로그인한 세션을 다시 씁니다. 대상 URL은 `CRM_BASE_URL`로 바꿀 수 있고 기본값은 `http://localhost:8081`입니다.

## CI & Test Reporting

GitHub Actions의 `CRM test suite`는 Java 17, Python 3.13, Chromium, Allure CLI를 준비한 뒤 H2 profile로 Spring Boot를 실행합니다. HTTP 응답을 polling해 준비 상태를 확인한 후 pytest를 실행하므로 고정된 sleep에만 의존하지 않습니다.

```text
Application startup
→ pytest + Playwright UI/API tests
→ Allure Results + Spring Boot log artifact
→ Allure HTML Report
→ GitHub Pages (master push)
```

PR에서는 두 가지를 더 실행합니다.

- **Impact tests:** 변경과 연결된 테스트를 실행하고 결과를 PR 댓글로 남깁니다.
- **Dependency audit:** Maven, Python, npm 패키지의 알려진 취약점을 검사합니다. 매주 월요일에도 실행합니다.

- [GitHub Actions 실행 결과](https://github.com/HyeokiHy/CRM/actions/workflows/test.yml?query=branch%3Amaster)
- [Allure HTML Report](https://hyeokihy.github.io/CRM/)

같은 workflow의 `test-postgres` job은 Compose와 같은 PostgreSQL 16에서 전체 테스트를 한 번 더 실행해, H2에서만 통과하는 문제를 찾습니다. `test-upgrade` job은 Flyway 도입 전 버전으로 만든 DB를 새 버전으로 올려 데이터가 그대로인지 확인하고, 그 DB에서 전체 테스트를 실행합니다. `test-performance` job은 거래 5,000건을 넣고 [속도](#성능-테스트)를 확인합니다. Allure Report는 H2 실행 결과로 만듭니다. Compose는 PostgreSQL까지 포함한 환경을 로컬에서 재현하기 위한 실행 경로입니다.

## Quick Start with Docker

Docker Desktop 또는 Docker Engine + Compose plugin이 필요합니다.

```bash
docker compose up --build
```

- Web: http://localhost:8081
- REST API: http://localhost:8081/api/deals

Compose는 PostgreSQL healthcheck가 성공한 뒤 `postgres` Spring Profile로 Application을 시작합니다. 기본 DB 계정은 **로컬 데모 전용 값**이며 실제 Secret이 아닙니다. 값을 바꾸려면 `.env.example`을 `.env`로 복사해 수정하세요. `.env`는 Git에서 제외됩니다.

Application이 실행 중일 때 host에서 같은 자동화 suite를 실행할 수 있습니다.

```bash
python -m pip install -r playwright/requirements.txt
python -m playwright install chromium
python -m pytest
```

종료:

```bash
docker compose down
```

`postgres-data` volume은 다음 실행에도 유지됩니다. 데이터를 함께 초기화하려면 `docker compose down -v`를 사용합니다.

## Application Domain

```text
Registration → Access → Go - No Go → Award → Closed
```

CRM은 영업기회의 생성·조회·수정·삭제, Stage별 pipeline board, 검색/필터, 금액 summary를 제공합니다. Stage 이동 시 고객정보와 예산, 기회 장소와 예상 품목, Admin 승인, Owner/Admin 권한을 순차적으로 확인합니다. 단계는 담당자와 같은 팀, PM 이상, 관리자만 옮길 수 있고, Award 승인은 관리자, 종료와 종료 되돌리기는 담당자와 관리자만 할 수 있습니다.

종료할 때는 카드의 `Close deal`에서 결과를 고릅니다.

- **수주(Won):** Award이고 주문이 있어야 합니다.
- **실주(Lost):** 어느 단계에서든 종료할 수 있고, 가격·경쟁사·예산·일정·기타 중 이유를 골라야 합니다. 주문이 있으면 실주로 종료할 수 없고, 실주한 Deal은 되돌리기 전까지 주문할 수 없습니다.
- 종료하면 확률은 수주 100%, 실주 0%로 정해지며 바꿀 수 없습니다. 되돌리면 종료 직전 단계로 가고 결과는 지워지지만 변경 이력에는 남습니다.
- 결과를 고르기 전 버전에서 종료한 Deal은 주문이 있으면 수주로 채웠습니다. 나머지는 결과가 비어 있고(`No result`), 되돌린 뒤 다시 종료하면 결과를 고를 수 있습니다. 이때 채운 값은 변경 이력에 남지 않습니다.

새 Deal은 Registration에서 시작합니다. 아래 경우에는 Access에서 바로 시작할 수 있습니다. 이때도 고객정보와 0보다 큰 예산이 필요합니다.

- **PM 이상과 관리자:** 고객과 관계없이 가능합니다.
- **영업사원의 재주문:** 같은 회사 이름으로 주문까지 간 Deal이 있으면 가능합니다. 본인이나 같은 팀이 담당한 Deal의 주문만 인정하고, 회사 이름은 대소문자와 공백 차이를 구분하지 않습니다.

### 고객사

상단의 `Customers`에서 고객사별 주소, 사업자번호, 대표 연락처와 거래, 주문 이력을 봅니다. 영업사원에게는 본인과 같은 팀의 Deal만 모아 보여줍니다.

- 고객사는 따로 등록하지 않고 Deal의 회사 이름으로 모읍니다. 대소문자와 공백만 다르면 같은 고객사입니다.
- 새 Deal에서는 목록에서 고객사를 고르거나 새 이름을 입력합니다. 비슷한 이름이 이미 있으면 알려줍니다.
- PM 이상과 관리자는 이름을 바꿀 수 있고, 이미 있는 이름으로 바꾸면 두 고객사가 합쳐집니다. 합친 뒤에는 되돌릴 수 없습니다. 이전 주문 알림의 회사 이름은 그대로 남습니다.
- 주소, 사업자번호, 대표 연락처도 PM 이상과 관리자가 입력합니다. 사업자번호는 10자리 형식만 확인하고 실제 등록 여부는 확인하지 않습니다.
- 영업사원은 본인 팀이 가장 먼저 거래를 시작한 고객사의 정보만 봅니다. 다른 팀 고객사의 이름으로 Deal을 만들거나 바꿔도 정보가 보이지 않습니다.
- 고객사를 합치면 남는 쪽의 정보를 우선하고 빈 항목만 채웁니다. 마지막 Deal이 없어지면 정보도 지워집니다.

데모 사용자:

- Admin: `Admin` / `Admin`
- 나머지 사용자의 비밀번호는 모두 `password`입니다.

| 사용자 | 직급 | 담당 제품군 팀 |
| --- | --- | --- |
| `J. Kim` | 영업사원 (SALES) | - |
| `D. Yoon` | PM | - |
| `S. Lee` | 팀장 (TEAM_LEAD) | AUTOMATION |
| `M. Han` | 팀장 (TEAM_LEAD) | ENERGY |
| `Y. Jung` | 영업사원 (SALES) | ENERGY |
| `C. Park` | C레벨 (C_LEVEL) | - |

사용자는 관리자만 상단의 `Users`에서 만들 수 있습니다. 새 사용자는 팀이 없는 영업사원이며, 같은 화면에서 직급과 팀을 바꾸고 비밀번호를 초기화합니다.

위 credential은 로컬 테스트를 위한 seed data입니다.

### 고객 정보와 금액 가리기

영업사원은 본인과 같은 팀 동료가 담당하는 Deal만 전부 볼 수 있습니다. PM 이상과 관리자는 모든 Deal을 봅니다. 팀은 Deal 담당자(owner)의 팀으로 판단하며, 팀이 없는 영업사원은 본인 Deal만 봅니다.

| 볼 수 없는 Deal에서 | 내용 |
| --- | --- |
| 가림 | 회사, 담당 연락처, 금액, 장소, 다음 액션, 실주 이유, 견적의 금액·제품·승인 내용, 첨부 파일 전체 |
| 보임 | 담당자, 단계, 수주·실주 결과, 확률, 우선순위, 마감일, 예상 품목, 견적 번호와 상태 |

- 서버가 값을 보내지 않으며, 가려진 값으로 검색해도 나오지 않습니다. 화면의 금액 합계와 고객사 수에서도 빠집니다.
- 제품군 승인을 맡은 팀은 다른 팀의 Deal이라도 그 견적의 제품과 금액을 볼 수 있습니다. 고객 정보는 가려집니다.

### 견적과 주문

Deal 카드의 `Quotes`에서 제품과 수량으로 견적을 만들고 주문으로 전환합니다. 예시 제품은 시작할 때 등록됩니다.

| 제품 | 제품군 | 단가 (해당 수량 이상) | 승인 팀 |
| --- | --- | --- | --- |
| Packaging Film Roll | PACKAGING | 1: $120 / 50: $110 / 200: $95 | - |
| Safety Sensor Kit | SAFETY | 1: $350 / 20: $320 / 100: $280 | - |
| Conveyor Controller | AUTOMATION | 1: $4,200 / 5: $3,950 / 20: $3,600 | AUTOMATION |
| Solar Inverter 10kW | ENERGY | 1: $8,900 / 10: $8,400 / 50: $7,700 | ENERGY |

- 구간 단가는 초과분이 아니라 **전체 수량**에 적용됩니다. 같은 제품이 여러 줄이면 합산합니다.
- **작성과 주문:** 영업사원은 담당 Deal만, PM 이상과 관리자는 모든 Deal에서 할 수 있습니다.
- **제품군 승인:** 승인 팀이 있는 제품군마다 그 팀의 승인이 필요합니다. 팀 소속이면 직급과 관계없이 승인할 수 있습니다.
- **금액 승인:** 견적 합계에 따라 아래 직급이나 그보다 높은 직급의 승인이 필요합니다. 필요한 직급은 견적을 만들 때 정해집니다.

  | 견적 합계 | 승인 직급 | 기준 금액 설정 |
  | --- | --- | --- |
  | $50,000 이상 | PM | `QUOTE_APPROVAL_PM_FROM` |
  | $100,000 이상 | 팀장 | `QUOTE_APPROVAL_TEAM_LEAD_FROM` |
  | $200,000 이상 | C레벨 | `QUOTE_APPROVAL_C_LEVEL_FROM` |

- **승인 요청:** 승인할 차례인 사람의 `Notifications`에 견적이 나타나고 버튼에 개수가 표시됩니다. 누르면 견적 창이 열립니다. 금액 승인 요청은 필요한 직급에게 보이고, 그 직급에 아무도 없으면 바로 위 직급에게 보입니다. 승인되거나 Deal이 실주로 종료되면 목록에서 사라지고, 실주를 되돌리면 다시 나타납니다.
- 직급과 팀이 맞으면 본인이 만든 견적도 승인할 수 있습니다.
- 관리자 권한만으로는 제품군이나 금액을 승인할 수 없습니다.
- 개발환경에서는 견적 화면의 `○○ 제품 견적 승인(테스트)` 버튼이 키를 발급하고, 이 키로 팀 승인을 대신할 수 있습니다. 키는 해당 견적과 제품군에만 유효합니다. 금액 승인은 대신할 수 없습니다. 운영에서는 `QUOTE_TEST_APPROVAL_ENABLED=false`로 끕니다.
- 견적이 있는 Deal은 삭제할 수 없습니다.
- 주문이 확정되면 Deal 담당자에게 알림이 생깁니다. 상단의 `Notifications`에서 현재 사용자의 알림을 볼 수 있습니다. 알림은 비동기로 만들어지며, 실패해도 주문은 유지되고 다시 시도하지 않습니다.

### 변경 이력

상단의 `Change history`에서 전체 이력을, 카드의 `History`에서 Deal 하나의 이력을 봅니다. 바꾼 사람, 시각, 바뀌기 전과 후의 값이 남습니다.

- **기록하는 변경:** Deal의 생성·수정·이동·삭제, 견적과 승인, 주문, 첨부 파일, 고객사 이름과 정보, 사용자 생성과 직급·팀, 비밀번호. 비밀번호는 바꾼 사실만 남깁니다.
- **열람:** 관리자는 모두 봅니다. PM 이상은 사용자 이력(생성, 직급·팀, 비밀번호)을 뺀 나머지를 모두 봅니다. 영업사원은 지금 볼 수 있는 Deal의 이력만 봅니다.
- **보존:** 이력을 고치거나 지우는 기능은 없습니다. Deal이나 고객사 정보를 지워도 이력은 남습니다. DB에 직접 접속하는 것까지 막지는 않습니다.
- 변경과 이력은 함께 저장되거나 함께 취소됩니다. 이 기능이 생기기 전의 변경은 남아 있지 않습니다.

### 실적

상단의 `Dashboard`에서 팀별 매출, 단계별 전환율, 승인 대기를 봅니다. 영업사원의 숫자에는 볼 수 있는 Deal만 들어갑니다. 볼 수 없는 Deal을 합계나 건수에 넣으면, 보이는 Deal을 빼서 다른 팀의 금액과 진행 상황을 알아낼 수 있기 때문입니다.

- **팀별 매출:** 담당자의 지금 팀으로 모읍니다. 예상 매출은 종료되지 않은 Deal의 금액에 확률을 곱한 값입니다.
- **수주와 실주:** 수주율은 수주 ÷ (수주 + 실주)를 건수로 계산합니다. 결과가 없는 예전 종료는 수주율에서 빼고 건수를 알려줍니다. 실주는 이유별로도 모읍니다.
- **단계별 전환율:** 단계를 거친 Deal 중 다음 단계로 간 비율입니다. 변경 이력으로 계산하므로 되돌린 Deal도 한 번 간 단계는 거친 것으로 셉니다. 실주한 Deal은 종료 직전 단계에서 멈춘 것으로 봅니다. Access에서 시작한 Deal은 Registration에 넣지 않습니다. 이력이 생기기 전에 만든 Deal은 Registration에서 시작한 것으로 보고, 지운 Deal은 빠집니다.
- **승인 대기:** 승인을 기다리는 견적 수를 승인할 팀과 직급별로 보여줍니다. 실주한 Deal의 견적은 뺍니다.

### 첨부 파일

Deal 카드의 `Files`에서 파일을 올립니다. Deal을 수정할 수 있는 담당자와 관리자만 올리고 지울 수 있고, 목록과 받기는 그 Deal의 고객 정보를 볼 수 있는 사람만 할 수 있습니다.

- 허용: PDF, CSV, Excel(`xls`, `xlsx`), PowerPoint(`ppt`, `pptx`), 이미지(`jpg`, `jpeg`, `png`, `gif`, `webp`). 파일당 10MB까지입니다.
- 확장자만 바꾼 파일을 막기 위해 내용도 확인합니다. 매크로가 든 `xlsx`, `pptx`와 암호를 건 Office 파일은 올릴 수 없습니다.
- 파일은 DB에 저장하며 Deal을 지우면 함께 지워집니다.

### 보안

- **비밀번호:** 솔트를 넣은 PBKDF2 해시로 저장합니다. 이전 버전의 평문 비밀번호는 시작할 때 해시로 바뀝니다.
- **비밀번호 변경:** 상단의 `Change password`에서 바꿉니다. 8자 이상이어야 하고 현재 비밀번호가 필요합니다. 바꾸면 다른 곳의 로그인은 모두 끝납니다.
- **비밀번호 초기화:** 관리자가 `Users`에서 임시 비밀번호를 발급합니다. 임시 비밀번호는 한 번만 보이고, 잠긴 계정도 풀립니다. 새 사용자와 초기화된 사용자는 비밀번호를 바꿔야 다른 기능을 쓸 수 있습니다.
- **로그인:** 화면 파일과 로그인 API를 뺀 모든 요청에 로그인이 필요합니다. 세션은 서버 메모리에 있고 2시간 동안 요청이 없으면 끝납니다(`SESSION_TIMEOUT`). 직급이나 팀을 바꾸면 이미 로그인한 사용자에게도 바로 적용됩니다.
- **세션 쿠키:** 스크립트가 읽을 수 없고(`HttpOnly`) 다른 사이트의 요청에는 붙지 않습니다(`SameSite=Strict`). HTTPS로 서비스할 때는 `SESSION_COOKIE_SECURE=true`로 실행합니다.
- **CSRF:** 데이터를 바꾸는 요청은 `XSRF-TOKEN` 쿠키의 값을 `X-XSRF-TOKEN` 헤더로도 보내야 합니다.
- **로그인 제한:** 비밀번호를 5번 연속 틀리면 그 계정을 15분 동안 잠급니다(`LOGIN_MAX_FAILURES`, `LOGIN_LOCK_DURATION`).
- **SQL 인젝션:** 모든 조회가 입력값을 파라미터로 전달합니다. 테스트가 주요 입력에 SQL을 넣어 확인합니다.
- **라이브러리:** `Dependency audit`이 PR, master 병합, 매주 월요일에 Maven, Python, npm 패키지의 알려진 취약점을 검사합니다.

## DB 구조 변경

DB 구조는 [Flyway](https://github.com/flyway/flyway)로 관리합니다. 앱이 시작할 때 `src/main/resources/db/migration`의 SQL 중 아직 실행하지 않은 것을 번호 순서대로 실행하고, DB의 `flyway_schema_history` 표에 남깁니다. H2와 PostgreSQL이 같은 SQL을 씁니다.

예전에는 앱이 구조를 자동으로 맞췄습니다. 이 방식은 표와 열을 추가하기만 하고 이미 있는 열의 허용 값은 고치지 못해, 제품군을 추가하면 빈 DB에서는 되지만 데이터가 있는 DB에서는 앱이 시작하지 못했습니다. CI의 DB는 늘 비어 있어 찾을 수 없던 문제입니다.

구조를 바꿀 때:

1. `V2__add_memo.sql`처럼 다음 번호의 파일을 추가합니다. 병합된 파일은 고치지 않습니다. 내용이 바뀌면 이미 실행한 DB에서 앱이 시작하지 않습니다.
2. 제품군, 단계, 직급 같은 enum에 값을 추가할 때도 DB의 허용 값(`check`)을 함께 바꿉니다.
3. `mvn package -DskipTests` 후 `python3 -m pytest db-upgrade`를 실행합니다. PostgreSQL과 `psql`이 필요하고, 접속 정보는 `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`로 정합니다.

`db-upgrade`의 테스트는 SQL로 만든 구조가 코드와 같은지, 예전 DB를 올려도 데이터가 그대로인지, 올릴 수 없는 DB를 건드리지 않고 멈추는지 확인합니다.

### Flyway 도입 전에 만든 PostgreSQL DB

새 버전을 처음 실행하면 기존 DB의 구조를 확인하고, `V1`까지 끝난 것으로 기록만 한 뒤 시작합니다. 데이터는 바꾸지 않습니다. 실행하기 전에 백업하세요.

```bash
docker compose up -d postgres
docker compose exec -T postgres pg_dump -U crm_demo b2b_crm > backup.sql
docker compose up --build
```

로그에 `beforeBaseline.sql` 오류가 나오며 앱이 시작하지 않으면 DB가 더 오래된 버전입니다. DB는 바뀌지 않았으므로, Flyway 도입 직전 버전(`git checkout c957c29`)을 한 번 실행해 구조를 맞춘 뒤 새 버전을 실행합니다. 데이터가 필요 없으면 `docker compose down -v`로 지우고 시작해도 됩니다.

## 성능 테스트

거래가 200건일 때와 5,000건일 때를 PostgreSQL에서 비교합니다. 고객사 500곳, 견적 2,500건, 이력 25,000건이 함께 들어갑니다.

| 확인하는 것 | 기준 | 이유 |
| --- | --- | --- |
| 요청 하나가 실행하는 SQL 수 | 200건일 때와 같고 20개 이하 | 컴퓨터 속도와 관계없이 늘 같은 값이라, 느려지기 전에 원인을 찾는다 |
| 응답 시간 (20번의 중앙값) | 0.5초 이하 | 1초 안에 화면이 바뀌도록 절반을 서버에 쓴다 |
| 보드 화면 열기 (5번의 중앙값) | 10초 이하 | 목표가 아니라 크게 느려지는 것을 막는 값이다 |

시간만 재면 놓치는 문제가 있습니다. 승인 요청 목록은 견적마다 SQL을 3개씩 더 실행했지만, 0.5초 안에 끝나 시간 기준은 통과했습니다. SQL 수로 찾아 고쳤습니다.

| 승인 요청 500건 | 고치기 전 | 고친 뒤 |
| --- | ---: | ---: |
| PM | 397ms, SQL 1,503개 | 24ms, SQL 5개 |
| 제품군 팀 | 420ms, SQL 1,504개 | 59ms, SQL 6개 |

시간은 개발용 컨테이너(CPU 4개)에서 잰 값이며 컴퓨터에 따라 달라집니다. CI의 측정값은 `test-performance` job의 실행 요약에 남습니다.

```bash
mvn package -DskipTests
python3 -m pytest performance
```

PostgreSQL과 `psql`이 필요하고, 접속 정보는 `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`로 정합니다.

## Tech Stack

| 영역 | 기술 |
| --- | --- |
| Application | Java 17, Spring Boot 4.1.4, Spring Web MVC, Spring Data JPA, Spring Security, HTML/CSS/JavaScript |
| Database | H2 (기본 로컬/CI), PostgreSQL 16 (Docker Compose/CI, `postgres` profile), Flyway |
| Test Automation | Python 3.13, pytest, Playwright, axe-core, Allure Report |
| Infrastructure | Docker, Docker Compose, GitHub Actions, GitHub Pages |

## 기존 로컬 실행 방식

H2 인메모리 DB는 그대로 기본값입니다.

```bash
mvn spring-boot:run
```

- Web: http://localhost:8081
- H2 Console: 환경 변수 `H2_CONSOLE_ENABLED=true`로 실행하면 http://localhost:8081/h2-console 에서 쓸 수 있습니다. SQL을 직접 실행하는 화면이라 기본으로 꺼져 있습니다.
- JDBC URL: `jdbc:h2:mem:b2b_crm`, User: `sa`, Password: 비워두기

로컬 PostgreSQL은 기존 `postgres` profile과 환경변수로 실행할 수 있습니다.

```powershell
$env:DB_URL="jdbc:postgresql://localhost:5432/b2b_crm"
$env:DB_USERNAME="crm_user"
$env:DB_PASSWORD="<local-password>"
mvn spring-boot:run -Dspring-boot.run.profiles=postgres
```

### 로컬 실행 Troubleshooting

포트가 이미 사용 중이면 해당 프로세스를 확인해 종료하거나 `--server.port=<다른 포트>`로 애플리케이션을 실행합니다.

## Limitations

- 데모 사용자의 비밀번호는 이 문서에 공개되어 있고, 첫 로그인 때 변경을 요구하지 않습니다. 관리자는 한 명이라 비밀번호를 잊으면 화면에서 초기화할 수 없습니다. 실제 서비스라면 데모 사용자 제거, secret 관리, HTTPS가 필요합니다.
- 세션도 앱 메모리에 있어, 앱을 다시 시작하면 모두 다시 로그인해야 합니다.
- 로그인 실패 횟수는 앱 메모리에 기록합니다. 다시 시작하면 초기화되고, 서버를 여러 대 띄우면 서버마다 따로 셉니다.
- 첨부 파일의 악성코드는 검사하지 않습니다.
- UI E2E가 생성한 데이터의 개별 cleanup과 persistent DB의 reset/parallel isolation 전략은 구현되어 있지 않습니다.
- 현재 자동화 범위는 Stage Rule과 Deal CRUD, 견적·주문과 승인, 직급·팀별 권한과 정보 가리기, 로그인과 보안, 첨부 파일, 고객사, 변경 이력, 실적의 기능 검증과 접근성 검사, 거래가 많을 때의 속도 확인입니다.
- 성능 테스트는 한 사람이 쓸 때만 잽니다. 여러 명이 동시에 쓸 때의 속도는 확인하지 않습니다. 보드는 거래를 모두 한 번에 그려, 거래 5,000건에서 여는 데 2초 넘게 걸립니다.
- DB 구조 변경은 자동으로 되돌릴 수 없습니다. 열이나 표를 지우는 변경은 백업이 있어야 되돌릴 수 있습니다.
- 접근성은 axe-core 자동 검사와 키보드 조작, 포커스, 안내 문구를 테스트로 확인합니다. 실제 화면 낭독기를 사용하는 사람의 평가를 대신하지 않으며, WCAG 준수를 인증받은 것은 아닙니다.
- Docker Compose의 기본 credential은 로컬 데모 전용입니다. 운영 환경 배포 구성을 의미하지 않습니다.

## License

[MIT License](LICENSE)
