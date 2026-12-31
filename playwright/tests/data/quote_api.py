import time

from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_test_data import DealTestData


def createQuote(api: APIRequestContext, deal: DealTestData, sku: str, quantity: int) -> dict:
    created = api.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    return addQuote(api, created.json()["id"], sku, quantity)


def addQuote(api: APIRequestContext, dealId: int, sku: str, quantity: int) -> dict:
    products = {item["sku"]: item["id"] for item in api.get("/api/products").json()}
    quote = api.post("/api/quotes", data={
        "dealId": dealId,
        "lines": [{"productId": products[sku], "quantity": quantity}],
    })
    assert quote.status == 201
    return quote.json()


def placeOrder(api: APIRequestContext, quoteId: int) -> APIResponse:
    return api.post(f"/api/quotes/{quoteId}/order")


def approveFamily(api: APIRequestContext, quoteId: int, family: str, **key: str) -> APIResponse:
    return api.post(f"/api/quotes/{quoteId}/approvals", data={"family": family, **key})


def approveAmount(api: APIRequestContext, quoteId: int) -> APIResponse:
    return api.post(f"/api/quotes/{quoteId}/amount-approval")


def notificationsFor(api: APIRequestContext, deal: DealTestData) -> list[dict]:
    """api로 로그인한 사용자가 받은 알림 중 이 Deal의 것."""
    response = api.get("/api/notifications")
    assert response.status == 200
    return [item for item in response.json() if item["company"] == deal.company]


def waitForNotifications(api: APIRequestContext, deal: DealTestData) -> list[dict]:
    """알림은 주문 응답 뒤에 비동기로 만들어지므로 나타날 때까지 기다린다."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if found := notificationsFor(api, deal):
            return found
        time.sleep(0.05)
    raise AssertionError(f"No notification for {deal.company} within 5 seconds.")
