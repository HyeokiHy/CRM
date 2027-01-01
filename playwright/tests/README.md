# CRM 테스트 자동화

## 테스트 자동화 개요

이 테스트 스위트는 Python, pytest, Playwright Sync API를 사용합니다. UI E2E 테스트는 브라우저 상호작용, 브라우저 기본 validation, 보드의 가시 상태를 검증합니다. API 테스트는 브라우저 없이 REST 계약과 서비스 수준 상태를 검증하며, 별도의 HTTP 라이브러리를 추가하지 않습니다.

## 테스트 구조

```text
playwright/tests/
├── api/            # 영업기회, 견적, 고객사, 변경 이력, 실적, 첨부 파일, 알림, 사용자, 정보 가리기, 보안의 REST 계약
├── data/           # Deal 테스트 데이터, 예시 파일, 로그인 세션, Deal·견적·이력 API helper
├── pages/          # 보드, Deal·견적 dialog, 로그인과 비밀번호 변경 화면의 locator와 조작
├── conftest.py     # base URL, 사용자별 로그인 세션, Deal 생성과 정리 fixture
└── test_*.py       # 화면에서 진행하는 업무 흐름
```

`pages/`는 반복되는 UI 상호작용과 locator를 관리합니다. `data/`는 재사용할 테스트 payload를 관리합니다. 각 테스트 파일은 business behavior와 assertion을 담당합니다.

## 테스트 시나리오

- **Smoke**: 5개 pipeline column이 렌더링되는지 확인하고, seed된 Registration Deal을 열어 dialog의 데이터가 채워지는지 확인합니다.
- **Registration validation**: Company, Contact, Owner, Next action 중 하나가 비어 있으면 제출을 차단하는지, 정상 Registration이 생성되어 보드에 표시되는지 검증합니다.
- **Registration → Access**: budget이 0인 경우 이동을 거부하고 Registration에 남기는지 검증합니다.
- **Access → Go - No Go**: Opportunity location과 Items or materials가 모두 필요한지 검증합니다.
- **Go - No Go → Award**: 일반 사용자를 거부하고 Admin을 허용하는지 검증합니다.
- **Won / Lost**: 수주는 주문이 있는 Award에서만, 실주는 주문이 없으면 어느 단계에서든 이유와 함께 종료되는지 검증합니다. 권한, 잘못된 결과, 되돌리기, 이력, 주문과 실주의 동시 요청도 확인합니다.
- **Deal API lifecycle**: 생성, 조회, 수정, 삭제 후 삭제된 resource의 not-found 응답을 검증합니다.
- **Move API contract**: Registration budget 규칙을 REST 경계에서 직접 검증합니다.
- **Move back**: 이전 단계와 기본 확률로 되돌리고, 첫 단계에서는 그대로 유지하는지 검증합니다. 다른 팀 영업사원의 이동은 앞뒤 모두 거부합니다. 방향이 잘못되면 거부합니다.
- **User creation**: 생성한 사용자는 일반 권한으로 로그인할 수 있고, 중복되거나 잘못된 입력은 거부하는지 검증합니다.
- **Attachments**: 허용 형식, 확장자만 바꾼 파일, 크기, 권한, Deal 삭제 시 정리를 검증합니다.
- **Login**: 로그인·로그아웃 화면, 세션이 끝났을 때 로그인 화면으로 돌아가는지 검증합니다. 다른 테스트는 `apiAs("사용자")`와 `signInAs("사용자")`로 이미 로그인한 세션을 다시 씁니다.
- **Accessibility**: 모든 화면과 창을 PC와 모바일 크기에서 axe-core로 검사하고, 키보드만으로 쓸 때 포커스를 잃지 않는지, 단계 이동과 검색 결과를 화면 낭독기에 알리는지 검증합니다.
- **Change history**: 변경마다 바꾼 사람과 전후 값이 남는지, 거부된 요청은 남지 않는지, 열람 범위와 수정 불가, 50건씩 이어 읽기를 검증합니다.
- **Customers**: 고객사별 정보의 입력과 열람 범위, 거래와 주문 이력, 표기 통일, 이름 변경과 합치기, 권한, 다른 팀 고객사가 드러나지 않는지 검증합니다.
- **Dashboard**: 매출과 수주율이 보드에서 볼 수 있는 Deal을 직접 더한 값과 같은지, 볼 수 없는 Deal이 생기거나 바뀌어도 숫자가 그대로인지, 전환율이 되돌리기, 실주, 시작 단계를 반영하는지, 승인 대기가 승인과 실주에 따라 줄어드는지 검증합니다.
- **Password**: 본인 변경, 관리자 초기화, 임시 비밀번호의 변경 강제, 다른 세션 종료와 추측 제한을 검증합니다.
- **Masking**: 다른 팀 Deal의 고객 정보와 금액이 조회, 검색, 등록, 견적, 알림, 첨부 파일 어디에서도 나오지 않는지 직급과 팀별로 검증합니다.
- **Security**: 로그인 없는 요청과 CSRF 토큰 없는 변경을 거부하는지, 세션이 로그인마다 바뀌고 로그아웃하면 끝나는지, 입력에 넣은 SQL이 글자로만 처리되는지, 로그인 실패 제한이 동시 시도에도 지켜지는지 검증합니다.
- **User management**: 관리자만 직급과 팀을 바꿀 수 있고, 바뀐 팀에 승인 요청이 바로 나타나는지 검증합니다.
- **Pending approvals**: 승인 요청이 담당 팀과 직급에게만 보이고 승인하거나 실주로 종료하면 사라지는지 검증합니다.
- **Quote API**: 수량 구간별 단가, 작성·주문 권한, 제품군 팀 승인과 금액별 직급 승인, 테스트 승인 키의 유효 범위, 중복 주문과 견적이 있는 Deal의 삭제 거부를 검증합니다.
- **Order notification**: 주문이 확정될 때만 Deal 담당자에게 알림이 하나 생기는지 검증합니다.
- **Quote → Order**: 견적 화면에서 승인이 필요 없는 견적, 테스트 키로 승인하는 견적, 팀원과 팀장이 나누어 승인하는 견적을 주문까지 진행합니다.

예전 DB를 새 버전으로 올리는 테스트는 앱을 직접 켜고 끄므로 [`db-upgrade/`](../../db-upgrade/test_upgrade.py)에 따로 있습니다. 실행 방법은 [README](../../README.md#db-구조-변경)에 있습니다.

각 테스트 함수의 docstring 첫 줄은 [연결 지도](../../impact-map/README.md#테스트-이름)와 PR 댓글에 표시되는 이름입니다.

## Business Rule Mapping

| Business rule | Test scenario | Expected result |
| --- | --- | --- |
| 브라우저에서 Registration 필수값 요구 | Registration validation | 브라우저가 제출을 차단하고 dialog를 유지합니다. |
| Registration → Access는 고객 정보와 양수 value 필요 | UI move 및 Move API contract | `400`, service message, Registration 상태가 변경되지 않음 |
| Access → Go - No Go는 location과 expected items 필요 | UI move | `400`, service message, Access 상태가 변경되지 않음 |
| Go - No Go → Award는 Admin 필요 | UI authorization | 일반 사용자는 `403`, Admin은 `200`, Award 및 probability 75 |
| 종료는 owner 또는 Admin 필요 | Close API | 다른 사용자는 `403`, Stage 유지 |
| 수주는 Award와 주문 필요 | Close API 및 dialog | 다른 단계 `400`, 주문 없음 `409`. 성공하면 probability 100 |
| 실주는 이유가 필요하고 주문이 없어야 함 | Close API 및 dialog | 이유 없음 `400`, 주문 있음 `409`. 성공하면 probability 0 |
| 실주한 Deal은 주문할 수 없음 | Order API | `409`, 되돌리면 주문 가능 |
| 종료한 Deal의 probability는 고정 | Update API 및 edit form | `400`, 화면에서는 항목 잠김 |
| 단계 이동은 담당자의 팀, PM 이상, Admin만 가능 | Move API 및 보드 | 다른 팀 영업사원은 `403`, Stage 유지. 화면에서는 버튼 잠김 |
| Closed 되돌리기는 owner 또는 Admin 필요 | Move back | 다른 사용자는 `403`, Closed 유지. owner와 Admin은 `200`, 종료 직전 단계와 그 단계의 probability |
| 수정으로는 Stage를 바꿀 수 없음 | Edit form 및 Update API | `400`, 기존 값 유지. 화면에서는 Stage 항목 잠김 |
| 수정과 삭제는 owner 또는 Admin 필요 | Update/Delete API 및 dialog | 다른 사용자 `403`, 로그인하지 않으면 `401` |
| 새 Deal은 Registration에서 생성, 재주문이거나 PM 이상이면 Access 가능 | Create API 및 dialog | 조건이 안 맞는 Access는 `403`, 그 이후 단계는 `400`. 화면에서는 두 단계만 선택 가능 |
| Deal CRUD endpoint는 resource 상태를 반영 | Deal API lifecycle | 생성 `201`, 조회/수정 `200`, 삭제 `204`, 이후 조회 `404` |

위 status code와 message는 `DealController`, `DealService`, `GlobalExceptionHandler` 구현을 기준으로 작성했습니다.

## 테스트 데이터

`newDeal()`은 UUID suffix가 포함된 company name을 생성합니다. 테스트가 서로의 카드를 선택하거나 동일 resource를 덮어쓰는 일을 방지합니다.

화면에서 Deal을 등록하는 테스트는 생성한 Deal을 실행 중인 H2 instance에 남깁니다. 기본 H2 database는 애플리케이션이 종료되면 다시 생성됩니다. `dealAt` fixture는 Registration에서 Deal을 만들어 원하는 단계까지 이동시키고, 테스트가 끝나면 삭제합니다. 견적이 있는 Deal은 삭제할 수 없으므로 견적 테스트의 데이터는 남습니다. 사용자를 삭제하는 API가 없어 생성한 사용자도 남습니다. persistent database 또는 병렬 CI를 도입할 때는 database reset 전략 또는 범위가 제한된 cleanup fixture를 추가해야 합니다. 이 작업에서는 그 구조를 의도적으로 추가하지 않았습니다.

## 테스트 실행

저장소 root에서 Spring Boot를 실행합니다.

```bash
mvn spring-boot:run
```

기존 의존성과 Chromium을 설치합니다.

```bash
python3 -m pip install -r playwright/requirements.txt
python3 -m playwright install chromium
```

저장소 root에서 전체 테스트를 실행합니다.

```bash
python3 -m pytest
```

기본 URL은 `http://localhost:8081`입니다. 다른 실행 중인 instance를 대상으로 실행하려면 `CRM_BASE_URL`을 설정합니다.

## UI E2E와 API 테스트의 역할

UI E2E 테스트는 실제 사용자 상호작용, 브라우저 기본 validation, 보드 상태를 검증합니다. API 테스트는 HTTP status, request/response 형식, service validation, 영속된 resource 상태를 검증합니다.

API 테스트는 모든 UI flow를 중복하지 않습니다. CRUD와 대표적인 stage transition REST contract를 제공하고, 브라우저 테스트는 사용자에게 보이는 동작과 authorization journey를 담당합니다.
