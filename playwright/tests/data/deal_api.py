from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_test_data import DealTestData
from data.quote_api import addQuote, placeOrder


STAGES = ["REGISTRATION", "ACCESS", "GO_NO_GO", "AWARD", "CLOSED"]


def moveDeal(api: APIRequestContext, dealId: int, direction: str) -> APIResponse:
    return api.patch(f"/api/deals/{dealId}/move", data={"direction": direction})


def closeDeal(api: APIRequestContext, dealId: int, outcome: str, lossReason: str | None = None) -> APIResponse:
    return api.patch(f"/api/deals/{dealId}/close", data={"outcome": outcome, "lossReason": lossReason})


def addOrder(api: APIRequestContext, dealId: int) -> None:
    """승인이 필요 없는 견적으로 주문한다. 견적이 생긴 Deal은 지울 수 없다."""
    ordered = placeOrder(api, addQuote(api, dealId, "PKG-100", 1)["id"])
    assert ordered.status == 200, ordered.text()


def createDealAt(api: APIRequestContext, deal: DealTestData, stage: str) -> int:
    """Registration에서 만들고 원하는 단계까지 이동한다. api는 관리자여야 한다. CLOSED면 Award에서 가격 때문에 실주로 종료한다."""
    created = api.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    dealId = created.json()["id"]
    for nextStage in STAGES[1:STAGES.index(stage) + 1]:
        moved = closeDeal(api, dealId, "LOST", "PRICE") if nextStage == "CLOSED" else moveDeal(api, dealId, "next")
        assert moved.status == 200, moved.text()
    return dealId


def createWonDeal(api: APIRequestContext, deal: DealTestData) -> int:
    dealId = createDealAt(api, deal, "AWARD")
    addOrder(api, dealId)
    closed = closeDeal(api, dealId, "WON")
    assert closed.status == 200, closed.text()
    return dealId
