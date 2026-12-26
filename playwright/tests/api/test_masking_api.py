from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext

from data import file_samples as files
from data.deal_test_data import DealTestData, newDeal
from data.quote_api import approveFamily, createQuote


MASKED_FIELDS = ("company", "contact", "value", "nextAction", "opportunityLocation")
ApiAs = Callable[[str], APIRequestContext]


def details(deal: DealTestData) -> dict:
    return {field: getattr(deal, field) for field in MASKED_FIELDS}


@pytest.mark.parametrize(
    ("name", "viewer", "owner", "visible"),
    [
        ("담당 영업사원", "J. Kim", "J. Kim", True),
        ("다른 팀 영업사원", "Y. Jung", "S. Lee", False),
        ("같은 팀 영업사원", "Y. Jung", "M. Han", True),
        ("팀이 없는 담당자의 거래를 보는 영업사원", "Y. Jung", "J. Kim", False),
        ("팀이 없는 영업사원", "J. Kim", "Y. Jung", False),
        ("담당자와 똑같이 팀이 없는 영업사원", "J. Kim", "C. Park", False),
        ("등록되지 않은 담당자의 거래를 보는 영업사원", "J. Kim", "Unknown", False),
        ("PM", "D. Yoon", "J. Kim", True),
        ("다른 팀 팀장", "S. Lee", "Y. Jung", True),
        ("C레벨", "C. Park", "J. Kim", True),
        ("관리자", "Admin", "J. Kim", True),
    ],
    ids=["owner", "other-team", "same-team", "owner-without-team", "viewer-without-team", "both-without-team", "unknown-owner",
         "pm", "other-team-lead", "c-level", "admin"],
)
def test_customer_and_amount_visibility(
    apiAs: ApiAs, dealAt: Callable[..., int], name: str, viewer: str, owner: str, visible: bool,
) -> None:
    """고객 정보와 금액 열람: {name}"""
    deal = newDeal(owner=owner)
    dealId = dealAt(deal)
    api = apiAs(viewer)

    detail = api.get(f"/api/deals/{dealId}").json()
    listed = next(item for item in api.get("/api/deals").json() if item["id"] == dealId)

    assert listed == detail
    assert detail["masked"] is not visible
    assert {field: detail[field] for field in MASKED_FIELDS} == (
        details(deal) if visible else dict.fromkeys(MASKED_FIELDS))
    assert (detail["owner"], detail["stageCode"], detail["expectedItems"]) == (
        owner, "REGISTRATION", deal.expectedItems)


def test_search_does_not_reveal_masked_values(apiAs: ApiAs, dealAt: Callable[..., int]) -> None:
    """가려진 값으로 검색해도 거래가 나오지 않는다"""
    deal = newDeal(owner="S. Lee", contact="Hidden Contact", nextAction="Hidden Action", opportunityLocation="Hidden Site")
    dealId = dealAt(deal)

    def found(viewer: str, search: str) -> bool:
        return dealId in [item["id"] for item in apiAs(viewer).get("/api/deals", params={"search": search}).json()]

    for text in (deal.company, deal.contact, deal.nextAction, deal.opportunityLocation):
        assert (found("S. Lee", text), found("J. Kim", text)) == (True, False)
    assert found("J. Kim", "S. Lee")


def test_deal_created_for_other_team_is_masked(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """다른 팀 담당자의 이름으로 등록하면 응답에서도 내용이 가려진다"""
    created = apiAs("J. Kim").post("/api/deals", data=newDeal(owner="S. Lee").apiPayload())

    assert (created.status, created.json()["masked"], created.json()["company"], created.json()["value"]) == (
        201, True, None, None)
    assert apiRequestContext.delete(f"/api/deals/{created.json()['id']}").status == 204


def test_quote_of_masked_deal_shows_only_status(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """다른 팀 거래의 견적은 번호와 상태만 보인다"""
    quote = createQuote(apiRequestContext, newDeal(owner="S. Lee"), "PKG-100", 600)

    masked = apiAs("J. Kim").get("/api/quotes", params={"dealId": quote["dealId"]}).json()

    assert masked == [quote | {
        "createdAt": masked[0]["createdAt"], "masked": True,
        "total": None, "lines": [], "approvals": [], "amountApproval": None, "orderNumber": None,
    }]


def test_team_approver_sees_quote_but_not_customer(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """제품군을 승인하는 다른 팀 영업사원은 견적 내용을 보지만 고객 정보는 볼 수 없다"""
    quote = createQuote(apiRequestContext, newDeal(owner="J. Kim"), "ENE-300", 1)
    api = apiAs("Y. Jung")

    pending = next(item for item in api.get("/api/quotes/pending-approvals").json() if item["quoteId"] == quote["id"])
    listed = api.get("/api/quotes", params={"dealId": quote["dealId"]}).json()[0]

    assert (pending["company"], pending["total"]) == (None, 8900)
    assert (listed["masked"], listed["total"], listed["lines"]) == (False, 8900, quote["lines"])
    assert api.get(f"/api/deals/{quote['dealId']}").json()["company"] is None
    assert approveFamily(api, quote["id"], "ENERGY").json()["total"] == 8900


def test_files_of_masked_deal_are_refused(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """다른 팀 거래의 첨부 파일은 이름도 볼 수 없고 받을 수도 없다"""
    dealId = dealAt(newDeal(owner="S. Lee"))
    uploaded = apiRequestContext.post(f"/api/deals/{dealId}/attachments", multipart={
        "file": {"name": "customer.pdf", "mimeType": "application/pdf", "buffer": files.PDF},
    }).json()

    for path in (f"/api/deals/{dealId}/attachments", f"/api/attachments/{uploaded['id']}/download"):
        assert apiAs("J. Kim").get(path).status == 403
        assert apiAs("D. Yoon").get(path).status == 200


def test_team_change_applies_to_masking_immediately(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int],
) -> None:
    """팀을 옮기면 볼 수 있는 거래가 바로 바뀐다"""
    dealId = dealAt(newDeal(owner="S. Lee"))
    member = next(item for item in apiRequestContext.get("/api/users").json() if item["username"] == "Y. Jung")

    def assign(team: str) -> None:
        assert apiRequestContext.patch(
            f"/api/users/{member['id']}/assignment", data={"jobLevel": "SALES", "team": team}).status == 200

    def masked() -> bool:
        return apiAs("Y. Jung").get(f"/api/deals/{dealId}").json()["masked"]

    assert masked()
    assign("AUTOMATION")
    try:
        assert not masked()
    finally:
        assign("ENERGY")
    assert masked()
