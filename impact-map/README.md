# CRM 연결 지도

업무 프로세스 → API → 서비스 → 규칙 → 객체의 연결과, 각 항목을 실제로 실행하는 테스트를 보여줍니다.
코드를 고치면 영향받는 테스트만 골라 실행합니다.

```bash
python3 impact-map/impactmap.py map    # 지도 만들기: 전체 테스트를 한 번 실행 (커밋된 상태에서)
python3 impact-map/impactmap.py check  # 변경의 영향 보기: map.html에도 표시
python3 impact-map/impactmap.py test   # 영향받는 테스트만 실행
```

필요한 것: JDK 17 이상, Maven, `playwright/requirements.txt`. 앱은 빈 포트에 자동으로 띄우고 끝나면 내립니다.
설치된 Chromium을 쓰려면 `IMPACTMAP_CHROMIUM`에 실행 파일 경로를 넣습니다.

## 지도 보기

`map.html`을 브라우저로 엽니다. 업무 영역에서 프로세스를 고르거나 검색하면 그 항목과 이어진 것만 그립니다.
항목마다 주소가 있어(`map.html#process-order`) 특정 화면을 바로 열 수 있습니다.

### 테스트 이름

테스트 함수의 docstring 첫 줄이 지도와 PR 댓글에 이름으로 나옵니다. 없으면 함수 이름을 씁니다.
`{이름}`은 `parametrize` 값으로 바뀝니다. 바꾼 이름은 `map`을 다시 실행하면 반영됩니다.

```python
@pytest.mark.parametrize(("quantity", "unitPrice"), [(1, 120), (50, 110)])
def test_unit_price_follows_quantity_tier(quantity, unitPrice):
    """수량 {quantity}개의 단가는 ${unitPrice}이다"""
```

## PR에서 자동 실행

`.github/workflows/impact.yml`이 PR의 기준 커밋으로 지도를 만들고, 영향받는 테스트만 실행해 결과를 PR 댓글 하나에 갱신합니다.
변경을 표시한 `map.html`도 내려받을 수 있습니다. 저장소에 커밋된 지도는 로컬용이며 CI는 쓰지 않습니다.
전체 테스트(`test.yml`)는 그대로 함께 실행합니다.

## 동작 방식

1. `java/Graph.java`가 JDK 컴파일러로 소스를 해석해 호출 관계를 뽑습니다.
2. `java/LineAgent.java`가 테스트마다 실행된 줄을 기록합니다.
3. `narrow.py`가 기준 커밋과 지금의 소스를 비교해 바뀐 메서드를 찾고, 그 메서드를 실행했던 테스트를 고릅니다.
   주석과 서식은 비교하지 않습니다. 본문이 같아도 import나 오버로딩 때문에 부르는 대상이 달라지면 바뀐 것으로 봅니다.

### 무엇이 바뀌면 어디까지 실행하나

테스트를 놓치지 않는 것이 줄이는 것보다 중요합니다. 확실한 경우만 좁히고, 모르는 모양의 변경은 넓게 봅니다.

| 바뀐 것 | 실행하는 테스트 |
|---|---|
| 메서드 | 그 메서드를 실행했던 테스트 |
| 새 메서드, 새 상수, 의존성만 추가한 생성자 | 추가로 고르지 않음. 이것을 쓰려고 바뀐 메서드로 판단 |
| 응답에 나올 수 있는 getter, 재정의, 새 API, 필드, enum·record 항목 | 그 클래스를 쓰는 모든 테스트 |
| 새 Java 파일 | 추가로 고르지 않음. 필터, 설정, 이벤트처럼 스스로 끼어들거나 기존 API와 주소가 겹치면 전체 |
| 테스트 코드(`conftest.py`, `data/`, `pages/` 포함) | 바뀐 함수나 상수를 이름으로 따라가 쓰는 테스트. 자동 fixture, pytest hook처럼 따라갈 수 없으면 전체 |
| 화면 코드(`static/`) | 모든 화면 테스트 |
| 앱 시작 때 실행되는 코드, 그런 클래스의 애너테이션, 설정, `pom.xml`, `requirements.txt` | 전체 |

이 규칙의 테스트는 앱 없이 실행합니다: `python3 -m pytest impact-map/test_narrow.py`

## 직접 관리하는 것

`processes.json`: 업무 영역과 프로세스 이름, 시작 API, 그 프로세스만 거치는 메서드, 서비스 밖에 있는 규칙, 메서드의 쉬운 이름(`labels`). 쉬운 이름이 없는 메서드는 코드 이름으로 보입니다. 코드에서 사라진 이름은 실행할 때 알려줍니다.

## 한계

- 로컬에서는 지도를 만든 뒤 변경이 쌓이면 다시 `map`을 실행해야 합니다.
- 테스트가 없는 코드는 알려주기만 합니다.
- 여러 테스트가 준비 단계에서 쓰는 코드(영업기회 등록 등)를 바꾸면 여전히 많은 테스트를 고릅니다.
- 스프링 이벤트와 `@Async`는 추적합니다. `@Scheduled`, 메시지 큐, 직접 만든 스레드는 다른 테스트의 기록에 섞일 수 있습니다. 현재 CRM에는 없습니다.
- 화면 코드(`static/`)는 파일 단위로만 판단해 화면 테스트를 모두 실행합니다.
