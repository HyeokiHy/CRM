from collections.abc import Callable
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_test_data import DealTestData, newDeal
from data.quote_api import createQuote, placeOrder


ApiAs = Callable[[str], APIRequestContext]


def named(company: str, **overrides: object) -> DealTestData:
    return DealTestData(company=company, **overrides)


def customer(api: APIRequestContext, name: str) -> dict | None:
    response = api.get("/api/customers")
    assert response.status == 200
    found = [item for item in response.json() if item["name"].lower() == name.lower()]
    assert len(found) <= 1
    return found[0] if found else None


def rename(api: APIRequestContext, name: str, newName: str) -> APIResponse:
    return api.patch("/api/customers", data={"name": name, "newName": newName})


def test_customer_shows_deals_and_orders(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """고객사마다 거래와 주문 이력, 주문 금액을 모아 보여준다"""
    deal = newDeal(owner="J. Kim")
    quote = createQuote(apiRequestContext, deal, "PKG-100", 2)
    order = placeOrder(apiRequestContext, quote["id"]).json()
    second = dealAt(named(deal.company, owner="S. Lee", value=5_000))

    found = customer(apiRequestContext, deal.company)

    assert (found["name"], found["orderTotal"]) == (deal.company, 240)
    assert [(item["id"], item["owner"], item["value"], len(item["orders"])) for item in found["deals"]] == [
        (second, "S. Lee", 5_000, 0), (quote["dealId"], "J. Kim", deal.value, 1),
    ]
    history = found["deals"][1]["orders"][0]
    assert (history["orderNumber"], history["total"]) == (order["orderNumber"], 240)


def test_sales_sees_only_customers_and_history_of_own_team(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """영업사원에게는 본인과 같은 팀의 고객사와 이력만 보인다"""
    hidden = newDeal(owner="S. Lee")
    placeOrder(apiRequestContext, createQuote(apiRequestContext, hidden, "PKG-100", 1)["id"])
    assert customer(apiAs("J. Kim"), hidden.company) is None

    own = dealAt(named(hidden.company, owner="J. Kim"))

    found = customer(apiAs("J. Kim"), hidden.company)
    assert (found["orderTotal"], [item["id"] for item in found["deals"]]) == (0, [own])
    assert len(customer(apiAs("D. Yoon"), hidden.company)["deals"]) == 2


def test_same_company_uses_known_spelling(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """대소문자와 공백만 다른 회사는 이미 있는 고객사 표기로 저장한다"""
    name = f"QA Known {uuid4().hex[:8]}"
    dealId = dealAt(named(name, owner="J. Kim"))
    typed = f"  {name.upper().replace(' ', '  ')} "

    second = dealAt(named(typed, owner="J. Kim"))

    assert apiRequestContext.get(f"/api/deals/{second}").json()["company"] == name
    corrected = apiAs("J. Kim").put(f"/api/deals/{second}", data=named(typed, owner="J. Kim").apiPayload())
    assert corrected.json()["company"] == name
    assert len(customer(apiRequestContext, name)["deals"]) == 2
    assert apiRequestContext.get(f"/api/deals/{dealId}").json()["company"] == name


def test_spelling_of_hidden_customer_is_not_revealed(apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int]) -> None:
    """다른 팀 고객사의 표기는 영업사원에게 드러나지 않는다"""
    name = f"QA Hidden {uuid4().hex[:8]}"
    dealAt(named(name, owner="S. Lee"))

    created = apiAs("J. Kim").post("/api/deals", data=named(name.lower(), owner="J. Kim").apiPayload())

    assert created.json()["company"] == name.lower()
    assert customer(apiAs("J. Kim"), name)["name"] == name.lower()
    assert len(customer(apiRequestContext, name)["deals"]) == 2
    assert apiRequestContext.delete(f"/api/deals/{created.json()['id']}").status == 204


def test_rename_changes_every_deal_and_merges(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """고객사 이름을 바꾸면 모든 거래에 반영되고, 이미 있는 이름이면 합쳐진다"""
    token = uuid4().hex[:8]
    short, full = f"QA Atlas {token}", f"QA Atlas Components {token}"
    ids = {dealAt(named(short, owner="J. Kim")), dealAt(named(short.upper(), owner="S. Lee"))}
    target = dealAt(named(full, owner="J. Kim"))
    pm = apiAs("D. Yoon")

    assert rename(pm, short, short.upper()).status == 204
    assert customer(pm, short)["name"] == short.upper()
    assert rename(pm, short, f" {full.lower()} ").status == 204

    assert customer(pm, short) is None
    merged = customer(pm, full)
    assert (merged["name"], {item["id"] for item in merged["deals"]}) == (full, ids | {target})
    assert {apiRequestContext.get(f"/api/deals/{dealId}").json()["company"] for dealId in ids} == {full}


@pytest.mark.parametrize(
    ("name", "actor", "status"),
    [("담당 영업사원", "J. Kim", 403), ("PM", "D. Yoon", 204), ("팀장", "S. Lee", 204), ("관리자", "Admin", 204)],
    ids=["sales", "pm", "team-lead", "admin"],
)
def test_rename_permission(
    apiAs: ApiAs, dealAt: Callable[..., int], name: str, actor: str, status: int,
) -> None:
    """고객사 이름 변경 권한: {name}"""
    deal = newDeal(owner="J. Kim")
    dealAt(deal)

    assert rename(apiAs(actor), deal.company, f"{deal.company} Renamed").status == status
    assert (customer(apiAs("Admin"), deal.company) is None) is (status == 204)


def test_invalid_rename_is_rejected(apiRequestContext: APIRequestContext, dealAt: Callable[..., int]) -> None:
    """없는 고객사와 빈 이름, 80자를 넘는 이름은 거부한다"""
    deal = newDeal()
    dealAt(deal)

    assert rename(apiRequestContext, "QA No Such Customer", "QA Other").status == 404
    assert rename(apiRequestContext, deal.company, "  ").status == 400
    assert rename(apiRequestContext, deal.company, "n" * 81).status == 400
    assert customer(apiRequestContext, deal.company) is not None
