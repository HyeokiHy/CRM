from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_api import closeDeal, createWonDeal, moveDeal
from data.deal_test_data import newDeal
from data.quote_api import addQuote, approveAmount, approveFamily, placeOrder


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


def test_order_requires_every_approval(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """제품군별 팀 승인과 금액 승인을 모두 받아야 주문할 수 있다"""
    quote = requestQuote(("PKG-100", 1), ("AUT-200", 1), ("ENE-300", 6)).json()
    quoteId = quote["id"]
    assert quote["total"] == 57_720
    assert quote["approvals"] == [
        {"family": "AUTOMATION", "approvedBy": None}, {"family": "ENERGY", "approvedBy": None},
    ]
    assert quote["amountApproval"] == {"requiredLevel": "PM", "approvedBy": None}

    for approve in (
        lambda: approveFamily(apiAs("M. Han"), quoteId, "ENERGY"),
        lambda: approveFamily(apiAs("S. Lee"), quoteId, "AUTOMATION"),
        lambda: approveAmount(apiAs("D. Yoon"), quoteId),
    ):
        rejected = placeOrder(apiRequestContext, quoteId)
        assert rejected.status == 403
        assert rejected.json()["message"] == "Approval is required before ordering."
        approved = approve()
        assert approved.status == 200

    body = approved.json()
    assert body["status"] == "READY"
    assert [item["approvedBy"] for item in body["approvals"]] == ["S. Lee", "M. Han"]
    assert body["amountApproval"]["approvedBy"] == "D. Yoon"
    ordered = placeOrder(apiRequestContext, quoteId)
    assert ordered.status == 200
    assert ordered.json()["orderNumber"].startswith("ORD-")


@pytest.mark.parametrize(
    ("name", "actor", "status"),
    [
        ("에너지 팀장", "M. Han", 200),
        ("에너지 팀원", "Y. Jung", 200),
        ("다른 팀의 팀장", "S. Lee", 403),
        ("C레벨", "C. Park", 403),
        ("관리자", "Admin", 403),
    ],
    ids=["lead", "member", "other-team", "c-level", "admin"],
)
def test_family_can_only_be_approved_by_its_team(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
    name: str,
    actor: str,
    status: int,
) -> None:
    """에너지 제품 승인: {name} → {status}"""
    quoteId = requestQuote(("ENE-300", 1)).json()["id"]

    assert approveFamily(apiAs(actor), quoteId, "ENERGY").status == status
    assert placeOrder(apiRequestContext, quoteId).status == status


@pytest.mark.parametrize(
    ("product", "quantity", "total", "level"),
    [
        ("SAF-100", 178, 49_840, None),
        ("SAF-100", 179, 50_120, "PM"),
        ("SAF-100", 357, 99_960, "PM"),
        ("SAF-100", 358, 100_240, "TEAM_LEAD"),
        ("SAF-100", 714, 199_920, "TEAM_LEAD"),
        ("SAF-100", 715, 200_200, "C_LEVEL"),
    ],
)
def test_required_level_rises_with_amount(
    requestQuote: Callable[..., APIResponse], product: str, quantity: int, total: int, level: str | None,
) -> None:
    """견적 금액 ${total}에 필요한 승인 직급: {level}"""
    quote = requestQuote((product, quantity)).json()

    assert quote["total"] == total
    assert quote["amountApproval"] == (level and {"requiredLevel": level, "approvedBy": None})
    assert quote["status"] == ("APPROVAL_REQUIRED" if level else "READY")


@pytest.mark.parametrize(
    ("sensors", "films", "total", "level"),
    [(133, 116, 50_000, "PM"), (299, 148, 100_000, "TEAM_LEAD"), (664, 128, 200_000, "C_LEVEL")],
)
def test_amount_limits_include_the_exact_amount(
    requestQuote: Callable[..., APIResponse], sensors: int, films: int, total: int, level: str,
) -> None:
    """정확히 ${total}이면 {level} 승인이 필요하다"""
    quote = requestQuote(("SAF-100", sensors), ("PKG-100", films)).json()

    assert quote["total"] == total
    assert quote["amountApproval"]["requiredLevel"] == level


@pytest.mark.parametrize(
    ("quantity", "lower", "approver"),
    [(600, "J. Kim", "D. Yoon"), (1100, "D. Yoon", "S. Lee"), (2200, "S. Lee", "C. Park"), (600, "J. Kim", "C. Park")],
    ids=["pm", "team-lead", "c-level", "higher-level"],
)
def test_amount_approval_requires_level(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
    quantity: int,
    lower: str,
    approver: str,
) -> None:
    """금액 승인: 직급이 낮은 {lower}는 거부, {approver}는 승인 (필름 {quantity}개)"""
    quoteId = requestQuote(("PKG-100", quantity)).json()["id"]

    assert approveAmount(apiAs(lower), quoteId).status == 403
    assert approveAmount(apiRequestContext, quoteId).status == 403
    approved = approveAmount(apiAs(approver), quoteId)
    assert approved.status == 200
    assert (approved.json()["status"], approved.json()["amountApproval"]["approvedBy"]) == ("READY", approver)
    assert approveAmount(apiAs("C. Park"), quoteId).status == 409


def test_amount_approval_is_rejected_when_not_needed(
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """소액 견적은 금액 승인 대상이 아니다"""
    quoteId = requestQuote(("PKG-100", 1)).json()["id"]

    assert approveAmount(apiAs("C. Park"), quoteId).status == 400


@pytest.mark.parametrize(
    ("name", "actor", "status"),
    [
        ("담당 영업사원", "J. Kim", 201),
        ("다른 영업사원", "Y. Jung", 403),
        ("PM", "D. Yoon", 201),
        ("관리자", "Admin", 201),
    ],
    ids=["owner", "other-sales", "pm", "admin"],
)
def test_quote_and_order_permission(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
    dealId: int,
    name: str,
    actor: str,
    status: int,
) -> None:
    """견적 작성과 주문: {name} → {status}"""
    quote = requestQuote(("PKG-100", 1)).json()
    productId = next(
        item["id"] for item in apiRequestContext.get("/api/products").json() if item["sku"] == "PKG-100"
    )

    created = apiAs(actor).post("/api/quotes", data={
        "dealId": dealId, "lines": [{"productId": productId, "quantity": 1}],
    })
    ordered = placeOrder(apiAs(actor), quote["id"])

    assert (created.status, ordered.status) == (status, 200 if status == 201 else status)
    quotes = apiRequestContext.get(f"/api/quotes?dealId={dealId}").json()
    assert len(quotes) == (2 if status == 201 else 1)
    assert quotes[-1]["status"] == ("ORDERED" if status == 201 else "READY")


def test_test_key_only_works_for_its_quote_family_and_latest_issue(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """테스트 승인 키는 해당 견적과 제품군에서 마지막에 발급한 것만 유효하다"""
    first = requestQuote(("AUT-200", 1), ("ENE-300", 1)).json()["id"]
    second = requestQuote(("ENE-300", 1)).json()["id"]

    def approve(quoteId: int, family: str, key: str) -> int:
        return approveFamily(apiAs("J. Kim"), quoteId, family, key=key).status

    assert approve(second, "ENERGY", "not-issued") == 403
    oldKey = issueKey(apiRequestContext, first, "ENERGY")
    issueKey(apiRequestContext, first, "AUTOMATION")
    issueKey(apiRequestContext, second, "ENERGY")

    assert approve(second, "ENERGY", oldKey) == 403
    assert approve(first, "AUTOMATION", oldKey) == 403
    newKey = issueKey(apiRequestContext, first, "ENERGY")
    assert approve(first, "ENERGY", oldKey) == 403
    assert approve(first, "ENERGY", newKey) == 200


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

    assert placeOrder(apiRequestContext, quoteId).status == 200
    assert placeOrder(apiRequestContext, quoteId).status == 409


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

    assert apiRequestContext.delete(f"/api/deals/{dealId}").status == 409
    assert apiRequestContext.get(f"/api/deals/{dealId}").status == 200


def pendingFor(api: APIRequestContext, quoteId: int) -> dict | None:
    response = api.get("/api/quotes/pending-approvals")
    assert response.status == 200
    return next((item for item in response.json() if item["quoteId"] == quoteId), None)


def test_pending_approvals_reach_only_responsible_users(
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """승인 요청은 담당 팀과 필요한 직급에게만 보이고 승인하면 사라진다"""
    quoteId = requestQuote(("ENE-300", 6)).json()["id"]

    def kinds(approver: str) -> tuple | None:
        item = pendingFor(apiAs(approver), quoteId)
        return item and (item["family"], item["requiredLevel"])

    assert {name: kinds(name) for name in ("Y. Jung", "M. Han", "D. Yoon", "S. Lee", "C. Park", "J. Kim", "Admin")} == {
        "Y. Jung": ("ENERGY", None), "M. Han": ("ENERGY", None), "D. Yoon": (None, "PM"),
        "S. Lee": None, "C. Park": None, "J. Kim": None, "Admin": None,
    }

    assert approveFamily(apiAs("Y. Jung"), quoteId, "ENERGY").status == 200
    assert (kinds("Y. Jung"), kinds("M. Han"), kinds("D. Yoon")) == (None, None, (None, "PM"))
    assert approveAmount(apiAs("D. Yoon"), quoteId).status == 200
    assert kinds("D. Yoon") is None


def test_pending_approvals_leave_out_lost_deals(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """실주한 거래의 견적은 승인 요청에서 빠지고, 되돌리면 팀과 직급 모두에게 다시 보인다"""
    quote = requestQuote(("ENE-300", 6)).json()

    def visible() -> list[bool]:
        return [pendingFor(apiAs(name), quote["id"]) is not None for name in ("Y. Jung", "D. Yoon")]

    assert visible() == [True, True]
    assert closeDeal(apiRequestContext, quote["dealId"], "LOST", "PRICE").status == 200
    assert visible() == [False, False]
    assert moveDeal(apiRequestContext, quote["dealId"], "back").status == 200
    assert visible() == [True, True]


def test_pending_approvals_keep_new_quote_of_won_deal(
    apiRequestContext: APIRequestContext, apiAs: Callable[[str], APIRequestContext],
) -> None:
    """수주한 거래에 추가한 견적은 승인 요청에 나타난다"""
    dealId = createWonDeal(apiRequestContext, newDeal())
    quoteId = addQuote(apiRequestContext, dealId, "ENE-300", 6)["id"]

    assert pendingFor(apiAs("Y. Jung"), quoteId) is not None


def test_pending_approvals_combine_team_and_level(
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """팀과 금액 승인을 모두 맡은 팀장에게는 한 견적이 한 번만 보인다"""
    quoteId = requestQuote(("ENE-300", 12)).json()["id"]

    response = apiAs("M. Han").get("/api/quotes/pending-approvals")
    items = [item for item in response.json() if item["quoteId"] == quoteId]
    assert [(item["family"], item["requiredLevel"]) for item in items] == [("ENERGY", "TEAM_LEAD")]


def test_higher_level_covers_level_without_members(
    apiRequestContext: APIRequestContext,
    apiAs: Callable[[str], APIRequestContext],
    requestQuote: Callable[..., APIResponse],
) -> None:
    """해당 직급에 아무도 없으면 바로 위 직급에게 승인 요청이 보인다"""
    quoteId = requestQuote(("PKG-100", 600)).json()["id"]
    users = apiRequestContext.get("/api/users").json()
    managers = [item for item in users if item["jobLevel"] == "PM"]

    def assign(item: dict, level: str) -> None:
        assert apiRequestContext.patch(
            f"/api/users/{item['id']}/assignment",
            data={"jobLevel": level, "team": item["team"]},
        ).status == 200

    try:
        for item in managers:
            assign(item, "SALES")
        assert pendingFor(apiAs("D. Yoon"), quoteId) is None
        assert pendingFor(apiAs("S. Lee"), quoteId)["requiredLevel"] == "PM"
        assert pendingFor(apiAs("C. Park"), quoteId) is None
    finally:
        for item in managers:
            assign(item, "PM")
