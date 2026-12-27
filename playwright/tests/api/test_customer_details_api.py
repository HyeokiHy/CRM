from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_test_data import DealTestData, newDeal


ApiAs = Callable[[str], APIRequestContext]
DETAILS = {"address": "서울시 중구 세종대로 110", "businessNumber": "123-45-67890", "contact": "02-120"}


def saveDetails(api: APIRequestContext, name: str, **details: str | None) -> APIResponse:
    return api.put("/api/customers/details", data={"name": name, **details})


def detailsOf(api: APIRequestContext, name: str) -> dict | None:
    """고객사가 목록에 없으면 실패한다."""
    return next(item for item in api.get("/api/customers").json() if item["name"] == name)["details"]


def rename(api: APIRequestContext, name: str, newName: str) -> None:
    assert api.patch("/api/customers", data={"name": name, "newName": newName}).status == 204


@pytest.fixture
def company(dealAt: Callable[..., int]) -> str:
    deal = newDeal(owner="J. Kim")
    dealAt(deal)
    return deal.company


@pytest.mark.parametrize(
    ("name", "actor", "status"),
    [("담당 영업사원", "J. Kim", 403), ("PM", "D. Yoon", 204), ("팀장", "S. Lee", 204), ("관리자", "Admin", 204)],
    ids=["sales", "pm", "team-lead", "admin"],
)
def test_details_permission(apiAs: ApiAs, company: str, name: str, actor: str, status: int) -> None:
    """고객사 정보 입력 권한: {name}"""
    assert saveDetails(apiAs(actor), company, **DETAILS).status == status

    assert detailsOf(apiAs("J. Kim"), company) == (DETAILS if status == 204 else None)


def test_details_can_be_corrected_and_cleared(apiRequestContext: APIRequestContext, company: str) -> None:
    """고객사 정보를 고치거나 비울 수 있고, 사업자번호는 같은 형식으로 저장된다"""
    assert saveDetails(apiRequestContext, company.upper(), **DETAILS | {"businessNumber": " 1234567890 "}).status == 204
    assert detailsOf(apiRequestContext, company) == DETAILS

    assert saveDetails(apiRequestContext, company, address=" ", contact="02-121").status == 204
    assert detailsOf(apiRequestContext, company) == {"address": None, "businessNumber": None, "contact": "02-121"}


@pytest.mark.parametrize(
    ("case", "field", "value"),
    [
        ("9자리 사업자번호", "businessNumber", "123-45-6789"),
        ("문자가 든 사업자번호", "businessNumber", "123-45-6789A"),
        ("201자 주소", "address", "a" * 201),
        ("81자 연락처", "contact", "1" * 81),
    ],
    ids=["short-number", "letter-in-number", "long-address", "long-contact"],
)
def test_invalid_details_are_rejected(
    apiRequestContext: APIRequestContext, company: str, case: str, field: str, value: str,
) -> None:
    """잘못된 고객사 정보는 저장하지 않는다: {case}"""
    rejected = saveDetails(apiRequestContext, company, **DETAILS | {field: value})

    assert (rejected.status, list(rejected.json()["fieldErrors"])) == (400, [field])
    assert detailsOf(apiRequestContext, company) is None


def test_details_of_unknown_customer_are_rejected(apiRequestContext: APIRequestContext) -> None:
    """거래가 없는 고객사에는 정보를 저장할 수 없다"""
    assert saveDetails(apiRequestContext, "QA No Such Customer", **DETAILS).status == 404


def test_other_team_cannot_read_details_by_creating_deal(
    apiAs: ApiAs, dealAt: Callable[..., int], company: str,
) -> None:
    """다른 팀 영업사원이 같은 회사로 거래를 만들어도 고객사 정보는 볼 수 없다"""
    assert saveDetails(apiAs("D. Yoon"), company, **DETAILS).status == 204

    dealAt(DealTestData(company=company, owner="Y. Jung"))

    assert detailsOf(apiAs("Y. Jung"), company) is None
    assert detailsOf(apiAs("J. Kim"), company) == DETAILS
    assert detailsOf(apiAs("S. Lee"), company) == DETAILS


def test_other_team_cannot_read_details_by_relabeling_older_deal(
    apiAs: ApiAs, dealAt: Callable[..., int],
) -> None:
    """다른 팀 영업사원이 예전 거래의 회사를 바꿔도 고객사 정보는 볼 수 없다"""
    older = newDeal(owner="Y. Jung")
    olderId = dealAt(older)
    deal = newDeal(owner="J. Kim")
    dealAt(deal)
    assert saveDetails(apiAs("D. Yoon"), deal.company, **DETAILS).status == 204

    payload = older.apiPayload() | {"company": deal.company}
    assert apiAs("Y. Jung").put(f"/api/deals/{olderId}", data=payload).status == 200

    assert detailsOf(apiAs("Y. Jung"), deal.company) is None
    assert detailsOf(apiAs("J. Kim"), deal.company) == DETAILS


@pytest.mark.parametrize("change", ["delete", "rename-company"], ids=["delete", "rename-company"])
def test_details_are_removed_with_last_deal(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: Callable[..., int], change: str,
) -> None:
    """마지막 거래가 없어지면 고객사 정보도 지워져 나중에 같은 이름을 쓴 팀에게 보이지 않는다: {change}"""
    deal = newDeal(owner="J. Kim")
    dealId = dealAt(deal)
    assert saveDetails(apiRequestContext, deal.company, **DETAILS).status == 204

    if change == "delete":
        assert apiAs("J. Kim").delete(f"/api/deals/{dealId}").status == 204
    else:
        payload = deal.apiPayload() | {"company": f"{deal.company} Moved"}
        assert apiAs("J. Kim").put(f"/api/deals/{dealId}", data=payload).status == 200
    dealAt(DealTestData(company=deal.company, owner="Y. Jung"))

    assert detailsOf(apiRequestContext, deal.company) is None


def test_details_follow_rename_and_fill_blanks_on_merge(
    apiRequestContext: APIRequestContext, dealAt: Callable[..., int], company: str,
) -> None:
    """이름을 바꾸면 정보도 따라가고, 합치면 남는 고객사의 정보를 우선하며 빈 항목만 채운다"""
    target = newDeal()
    dealAt(target)
    renamed = f"{company} New"
    assert saveDetails(apiRequestContext, company, **DETAILS).status == 204

    rename(apiRequestContext, company, company.upper())
    assert detailsOf(apiRequestContext, company.upper()) == DETAILS
    rename(apiRequestContext, company, renamed)
    assert detailsOf(apiRequestContext, renamed) == DETAILS

    assert saveDetails(apiRequestContext, target.company, contact="02-999").status == 204
    rename(apiRequestContext, renamed, target.company)
    assert detailsOf(apiRequestContext, target.company) == DETAILS | {"contact": "02-999"}
