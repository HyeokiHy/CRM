"""거래를 수주나 실주로 종료하는 규칙."""
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from playwright.sync_api import APIRequestContext

from data.deal_api import addOrder, closeDeal, createDealAt, createWonDeal, moveDeal
from data.deal_test_data import newDeal
from data.history_api import changesOf, historyOf
from data.quote_api import addQuote, placeOrder


ApiAs = Callable[[str], APIRequestContext]
DealAt = Callable[..., int]
OPEN_STAGES = [("REGISTRATION", 10), ("ACCESS", 45), ("GO_NO_GO", 25), ("AWARD", 75)]


def state(api: APIRequestContext, dealId: int) -> tuple:
    deal = api.get(f"/api/deals/{dealId}").json()
    return deal["stageCode"], deal["probability"], deal["outcome"], deal["lossReason"]


@pytest.mark.parametrize(("stage", "probability"), OPEN_STAGES)
def test_deal_can_be_lost_from_any_stage_and_reopened_there(
    apiAs: ApiAs, dealAt: DealAt, stage: str, probability: int,
) -> None:
    """{stage}에서 실주로 종료하면 확률이 0%가 되고, 되돌리면 {stage}로 돌아가며 결과가 지워진다"""
    owner = apiAs("J. Kim")
    dealId = dealAt(newDeal(owner="J. Kim"), stage)

    assert closeDeal(owner, dealId, "LOST", "COMPETITOR").status == 200
    assert state(owner, dealId) == ("CLOSED", 0, "LOST", "COMPETITOR")

    assert moveDeal(owner, dealId, "back").status == 200
    assert state(owner, dealId) == (stage, probability, None, None)


def test_award_deal_with_order_can_be_won(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """주문이 있는 Award는 수주로 종료되어 확률이 100%가 되고, 되돌리면 Award로 돌아간다"""
    owner = apiAs("J. Kim")
    dealId = createDealAt(apiRequestContext, newDeal(owner="J. Kim"), "AWARD")
    addOrder(owner, dealId)

    assert closeDeal(owner, dealId, "WON").status == 200
    assert state(owner, dealId) == ("CLOSED", 100, "WON", None)

    assert moveDeal(owner, dealId, "back").status == 200
    assert state(owner, dealId) == ("AWARD", 75, None, None)


@pytest.mark.parametrize("stage", ["REGISTRATION", "ACCESS", "GO_NO_GO"])
def test_deal_cannot_be_won_before_award(apiRequestContext: APIRequestContext, stage: str) -> None:
    """주문이 있어도 {stage}에서는 수주로 종료할 수 없다"""
    dealId = createDealAt(apiRequestContext, newDeal(), stage)
    addOrder(apiRequestContext, dealId)
    before = state(apiRequestContext, dealId)

    rejected = closeDeal(apiRequestContext, dealId, "WON")

    assert (rejected.status, rejected.json()["message"]) == (400, "Only an Award deal can be closed as won.")
    assert state(apiRequestContext, dealId) == before


def test_quote_without_order_is_not_enough_to_win(apiRequestContext: APIRequestContext) -> None:
    """견적만 있고 주문이 없으면 관리자도 수주로 종료할 수 없다"""
    dealId = createDealAt(apiRequestContext, newDeal(), "AWARD")
    addQuote(apiRequestContext, dealId, "PKG-100", 1)

    rejected = closeDeal(apiRequestContext, dealId, "WON")

    assert (rejected.status, rejected.json()["message"]) == (409, "A deal needs an order to be closed as won.")
    assert state(apiRequestContext, dealId) == ("AWARD", 75, None, None)


def test_order_of_another_deal_does_not_count(apiRequestContext: APIRequestContext, dealAt: DealAt) -> None:
    """같은 고객사의 다른 거래에 주문이 있어도 수주로 종료할 수 없다"""
    deal = newDeal()
    addOrder(apiRequestContext, createDealAt(apiRequestContext, deal, "AWARD"))
    dealId = dealAt(deal, "AWARD")

    assert closeDeal(apiRequestContext, dealId, "WON").status == 409


def test_deal_with_order_cannot_be_lost(apiRequestContext: APIRequestContext) -> None:
    """주문이 있는 거래는 실주로 종료할 수 없다"""
    dealId = createDealAt(apiRequestContext, newDeal(), "AWARD")
    addOrder(apiRequestContext, dealId)

    rejected = closeDeal(apiRequestContext, dealId, "LOST", "PRICE")

    assert (rejected.status, rejected.json()["message"]) == (409, "A deal with an order cannot be closed as lost.")
    assert state(apiRequestContext, dealId) == ("AWARD", 75, None, None)


def test_lost_deal_cannot_be_ordered_until_reopened(apiRequestContext: APIRequestContext) -> None:
    """실주한 거래의 견적은 주문할 수 없고, 되돌리면 주문할 수 있다"""
    dealId = createDealAt(apiRequestContext, newDeal(), "ACCESS")
    quoteId = addQuote(apiRequestContext, dealId, "PKG-100", 1)["id"]
    assert closeDeal(apiRequestContext, dealId, "LOST", "BUDGET").status == 200

    rejected = placeOrder(apiRequestContext, quoteId)
    assert (rejected.status, rejected.json()["message"]) == (409, "A lost deal cannot be ordered. Reopen it first.")
    assert apiRequestContext.get("/api/quotes", params={"dealId": dealId}).json()[0]["status"] == "READY"

    assert moveDeal(apiRequestContext, dealId, "back").status == 200
    assert placeOrder(apiRequestContext, quoteId).status == 200


@pytest.mark.parametrize(
    ("name", "payload", "message"),
    [
        ("이유 없는 실주", {"outcome": "LOST"}, "Choose a reason to close the deal as lost."),
        ("이유 있는 수주", {"outcome": "WON", "lossReason": "PRICE"}, "Only a lost deal can have a loss reason."),
        ("결과 없음", {}, "Invalid request."),
        ("없는 결과", {"outcome": "DRAW"}, None),
        ("없는 이유", {"outcome": "LOST", "lossReason": "WEATHER"}, None),
    ],
    ids=["lost-without-reason", "won-with-reason", "no-outcome", "unknown-outcome", "unknown-reason"],
)
def test_invalid_result_is_rejected(
    apiRequestContext: APIRequestContext, dealAt: DealAt, name: str, payload: dict, message: str | None,
) -> None:
    """잘못된 결과로는 종료되지 않는다: {name}"""
    dealId = dealAt(newDeal(), "AWARD")

    rejected = apiRequestContext.patch(f"/api/deals/{dealId}/close", data=payload)

    assert rejected.status == 400
    if message:
        assert rejected.json()["message"] == message
    assert state(apiRequestContext, dealId) == ("AWARD", 75, None, None)


@pytest.mark.parametrize(
    ("name", "actor", "message"),
    [
        ("담당자", "Y. Jung", None),
        ("관리자", "Admin", None),
        ("같은 팀 팀장", "M. Han", "Only the deal owner or an admin can close a deal."),
        ("PM", "D. Yoon", "Only the deal owner or an admin can close a deal."),
        ("C레벨", "C. Park", "Only the deal owner or an admin can close a deal."),
        ("다른 팀 영업사원", "J. Kim", "Only the owner's team, a PM or above, or an admin can move this deal."),
    ],
    ids=["owner", "admin", "same-team", "pm", "c-level", "other-sales"],
)
def test_only_owner_or_admin_can_close(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: DealAt, name: str, actor: str, message: str | None,
) -> None:
    """거래 종료 권한: {name}"""
    dealId = dealAt(newDeal(owner="Y. Jung"), "ACCESS")

    closed = closeDeal(apiAs(actor), dealId, "LOST", "PRICE")

    assert closed.status == (403 if message else 200)
    if message:
        assert closed.json()["message"] == message
    assert state(apiRequestContext, dealId)[0] == ("ACCESS" if message else "CLOSED")


def test_closed_deal_cannot_be_closed_again(apiRequestContext: APIRequestContext, dealAt: DealAt) -> None:
    """종료한 거래의 결과는 되돌리지 않고 바꿀 수 없다"""
    dealId = dealAt(newDeal(), "CLOSED")

    assert closeDeal(apiRequestContext, dealId, "LOST", "OTHER").status == 409
    assert moveDeal(apiRequestContext, dealId, "next").status == 409
    assert state(apiRequestContext, dealId) == ("CLOSED", 0, "LOST", "PRICE")


def test_next_does_not_close_without_result(apiRequestContext: APIRequestContext, dealAt: DealAt) -> None:
    """Award에서 다음 단계로 이동해 결과 없이 종료할 수 없다"""
    dealId = dealAt(newDeal(), "AWARD")

    rejected = moveDeal(apiRequestContext, dealId, "next")

    assert (rejected.status, rejected.json()["message"]) == (400, "Close the deal as won or lost instead.")
    assert state(apiRequestContext, dealId) == ("AWARD", 75, None, None)


def test_probability_of_lost_deal_is_fixed(apiRequestContext: APIRequestContext, dealAt: DealAt) -> None:
    """실주한 거래의 확률을 고쳐 예상 금액에 다시 넣을 수 없다"""
    deal = newDeal()
    dealId = dealAt(deal, "CLOSED")
    payload = deal.apiPayload() | {"stage": "CLOSED"}

    rejected = apiRequestContext.put(f"/api/deals/{dealId}", data=payload | {"probability": 50})
    assert (rejected.status, rejected.json()["message"]) == (400, "The probability of a closed deal cannot be changed.")

    edited = apiRequestContext.put(f"/api/deals/{dealId}", data=payload | {"probability": 0, "nextAction": "Later"})
    assert edited.status == 200
    assert (edited.json()["nextAction"], edited.json()["outcome"]) == ("Later", "LOST")


def test_other_team_does_not_see_loss_reason(apiAs: ApiAs, dealAt: DealAt) -> None:
    """볼 수 없는 거래의 실주 이유는 보내지 않는다"""
    dealId = dealAt(newDeal(owner="S. Lee"), "CLOSED")

    assert state(apiAs("Y. Jung"), dealId) == ("CLOSED", 0, "LOST", None)
    listed = next(item for item in apiAs("Y. Jung").get("/api/deals").json() if item["id"] == dealId)
    assert listed["lossReason"] is None


def test_result_is_kept_in_history_after_reopening(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """종료를 되돌려도 누가 어떤 결과와 이유로 종료했는지 이력에 남는다"""
    dealId = createDealAt(apiRequestContext, newDeal(owner="J. Kim"), "AWARD")
    owner = apiAs("J. Kim")
    assert closeDeal(owner, dealId, "LOST", "SCHEDULE").status == 200
    assert moveDeal(apiRequestContext, dealId, "back").status == 200
    addOrder(owner, dealId)
    assert closeDeal(owner, dealId, "WON").status == 200

    won, _, _, reopened, lost = historyOf(apiRequestContext, dealId)[:5]

    assert [(item["action"], item["actor"]) for item in (won, reopened, lost)] == [
        ("DEAL_WON", "J. Kim"), ("DEAL_MOVED", "Admin"), ("DEAL_LOST", "J. Kim")]
    assert changesOf(lost) == {
        "stage": ("AWARD", "CLOSED"), "outcome": (None, "LOST"), "lossReason": (None, "SCHEDULE"), "probability": ("75", "0")}
    assert changesOf(reopened) == {
        "stage": ("CLOSED", "AWARD"), "outcome": ("LOST", None), "lossReason": ("SCHEDULE", None), "probability": ("0", "75")}
    assert changesOf(won) == {"stage": ("AWARD", "CLOSED"), "outcome": (None, "WON"), "probability": ("75", "100")}


def test_won_deal_can_be_ordered_again(apiRequestContext: APIRequestContext) -> None:
    """수주한 거래에는 추가 주문을 할 수 있다"""
    dealId = createWonDeal(apiRequestContext, newDeal())

    addOrder(apiRequestContext, dealId)

    assert state(apiRequestContext, dealId) == ("CLOSED", 100, "WON", None)


def test_order_and_loss_at_the_same_time_cannot_both_succeed(apiRequestContext: APIRequestContext, baseUrl: str) -> None:
    """주문과 실주 종료가 동시에 들어와도 주문이 있는 실주는 생기지 않는다"""
    cookies = {item["name"]: item["value"] for item in apiRequestContext.storage_state()["cookies"]}
    headers = {
        "Content-Type": "application/json", "X-XSRF-TOKEN": cookies["XSRF-TOKEN"],
        "Cookie": "; ".join(f"{name}={value}" for name, value in cookies.items()),
    }

    def send(call: tuple[str, str, dict]) -> int:
        method, path, body = call
        try:
            return urlopen(Request(f"{baseUrl}{path}", json.dumps(body).encode(), headers, method=method)).status
        except HTTPError as error:
            return error.code

    with ThreadPoolExecutor(2) as pool:
        for _ in range(10):
            dealId = createDealAt(apiRequestContext, newDeal(), "REGISTRATION")
            quoteId = addQuote(apiRequestContext, dealId, "PKG-100", 1)["id"]
            statuses = list(pool.map(send, [
                ("POST", f"/api/quotes/{quoteId}/order", {}),
                ("PATCH", f"/api/deals/{dealId}/close", {"outcome": "LOST", "lossReason": "PRICE"}),
            ]))
            assert sorted(statuses) == [200, 409]
