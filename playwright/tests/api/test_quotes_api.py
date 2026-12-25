from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_api import ADMIN
from data.deal_test_data import newDeal


@pytest.fixture
def dealId(apiRequestContext: APIRequestContext) -> int:
    created = apiRequestContext.post("/api/deals", data=newDeal().apiPayload())
    assert created.status == 201
    return created.json()["id"]


@pytest.fixture
def requestQuote(apiRequestContext: APIRequestContext, dealId: int) -> Callable[..., APIResponse]:
    products = {item["sku"]: item["id"] for item in apiRequestContext.get("/api/products").json()}

    def create(*lines: tuple[str, int]) -> APIResponse:
        return apiRequestContext.post("/api/quotes", data={
            "dealId": dealId,
            "lines": [{"productId": products[sku], "quantity": quantity} for sku, quantity in lines],
        })

    return create


def issueKey(api: APIRequestContext, quoteId: int, family: str) -> str:
    issued = api.post(f"/api/quotes/{quoteId}/test-approval-key", data={"family": family})
    assert issued.status == 200
    return issued.json()["key"]


def approve(api: APIRequestContext, quoteId: int, family: str, key: str) -> APIResponse:
    return api.post(f"/api/quotes/{quoteId}/approvals", data={"family": family, "key": key})


def order(api: APIRequestContext, quoteId: int) -> APIResponse:
    return api.post(f"/api/quotes/{quoteId}/order")


@pytest.mark.parametrize(
    ("quantity", "unitPrice"),
    [(1, 120), (49, 120), (50, 110), (199, 110), (200, 95)],
)
def test_unit_price_follows_quantity_tier(
    requestQuote: Callable[..., APIResponse], quantity: int, unitPrice: int,
) -> None:
    """수량 {quantity}개의 단가는 ${unitPrice}이다"""
    created = requestQuote(("PKG-100", quantity))

    assert created.status == 201
    quote = created.json()
    assert quote["lines"][0]["unitPrice"] == unitPrice
    assert quote["total"] == unitPrice * quantity


def test_repeated_product_is_priced_by_combined_quantity(
    requestQuote: Callable[..., APIResponse],
) -> None:
    """같은 제품을 여러 줄에 넣으면 합산 수량으로 단가를 정한다"""
    quote = requestQuote(("PKG-100", 30), ("SAF-100", 1), ("PKG-100", 20)).json()

    assert [(line["sku"], line["quantity"], line["unitPrice"]) for line in quote["lines"]] == [
        ("PKG-100", 50, 110), ("SAF-100", 1, 350),
    ]
    assert quote["total"] == 5_850


@pytest.mark.parametrize("quantities", [(0,), (-1,), (100_001,), (60_000, 60_000)])
def test_quote_rejects_quantity_out_of_range(
    apiRequestContext: APIRequestContext,
    requestQuote: Callable[..., APIResponse],
    dealId: int,
    quantities: tuple[int, ...],
) -> None:
    """허용 범위를 벗어난 수량으로 견적을 만들 수 없다: {quantities}"""
    assert requestQuote(*(("PKG-100", quantity) for quantity in quantities)).status == 400
    assert apiRequestContext.get(f"/api/quotes?dealId={dealId}").json() == []


def test_order_requires_every_family_approval(
    apiRequestContext: APIRequestContext, requestQuote: Callable[..., APIResponse],
) -> None:
    """필요한 제품군 승인을 모두 받아야 주문할 수 있다"""
    quote = requestQuote(("PKG-100", 1), ("AUT-200", 1), ("ENE-300", 1)).json()
    quoteId = quote["id"]
    assert quote["status"] == "APPROVAL_REQUIRED"
    assert quote["approvals"] == [
        {"family": "AUTOMATION", "approver": "S. Lee", "approved": False},
        {"family": "ENERGY", "approver": "M. Han", "approved": False},
    ]

    energyKey = issueKey(apiRequestContext, quoteId, "ENERGY")
    assert approve(apiRequestContext, quoteId, "ENERGY", energyKey).json()["status"] == "APPROVAL_REQUIRED"
    rejected = order(apiRequestContext, quoteId)
    assert rejected.status == 403
    assert rejected.json()["message"] == "Product approval is required before ordering."

    automationKey = issueKey(apiRequestContext, quoteId, "AUTOMATION")
    assert approve(apiRequestContext, quoteId, "AUTOMATION", automationKey).json()["status"] == "READY"
    ordered = order(apiRequestContext, quoteId)
    assert ordered.status == 200
    assert ordered.json()["status"] == "ORDERED"
    assert ordered.json()["orderNumber"].startswith("ORD-")


def test_approval_key_only_works_for_its_quote_family_and_latest_issue(
    apiRequestContext: APIRequestContext, requestQuote: Callable[..., APIResponse],
) -> None:
    """승인 키는 해당 견적과 제품군에서 마지막에 발급한 것만 유효하다"""
    first = requestQuote(("AUT-200", 1), ("ENE-300", 1)).json()["id"]
    second = requestQuote(("ENE-300", 1)).json()["id"]
    assert approve(apiRequestContext, second, "ENERGY", "not-issued").status == 403
    oldKey = issueKey(apiRequestContext, first, "ENERGY")
    issueKey(apiRequestContext, first, "AUTOMATION")
    issueKey(apiRequestContext, second, "ENERGY")

    assert approve(apiRequestContext, second, "ENERGY", oldKey).status == 403
    assert approve(apiRequestContext, first, "AUTOMATION", oldKey).status == 403
    newKey = issueKey(apiRequestContext, first, "ENERGY")
    assert approve(apiRequestContext, first, "ENERGY", oldKey).status == 403
    assert approve(apiRequestContext, first, "ENERGY", newKey).status == 200


def test_quote_response_does_not_expose_issued_key(
    apiRequestContext: APIRequestContext, requestQuote: Callable[..., APIResponse], dealId: int,
) -> None:
    """견적 조회 결과에 승인 키가 노출되지 않는다"""
    key = issueKey(apiRequestContext, requestQuote(("ENE-300", 1)).json()["id"], "ENERGY")

    assert key not in apiRequestContext.get(f"/api/quotes?dealId={dealId}").text()


def test_quote_can_be_ordered_only_once(
    apiRequestContext: APIRequestContext, requestQuote: Callable[..., APIResponse],
) -> None:
    """견적 하나는 한 번만 주문할 수 있다"""
    quoteId = requestQuote(("PKG-100", 1)).json()["id"]

    assert order(apiRequestContext, quoteId).status == 200
    assert order(apiRequestContext, quoteId).status == 409


def test_approval_is_rejected_for_family_that_does_not_need_it(
    apiRequestContext: APIRequestContext, requestQuote: Callable[..., APIResponse],
) -> None:
    """승인이 필요 없는 제품군에는 승인 키를 발급하지 않는다"""
    quoteId = requestQuote(("PKG-100", 1)).json()["id"]

    issued = apiRequestContext.post(
        f"/api/quotes/{quoteId}/test-approval-key", data={"family": "PACKAGING"},
    )
    assert issued.status == 400


def test_deal_with_quote_cannot_be_deleted(
    apiRequestContext: APIRequestContext, requestQuote: Callable[..., APIResponse], dealId: int,
) -> None:
    """견적이 있는 영업기회는 삭제할 수 없다"""
    assert requestQuote(("PKG-100", 1)).status == 201

    assert apiRequestContext.delete(f"/api/deals/{dealId}", data=ADMIN).status == 409
    assert apiRequestContext.get(f"/api/deals/{dealId}").status == 200
