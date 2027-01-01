from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

import pytest
from playwright.sync_api import APIRequestContext

from data.deal_api import closeDeal, createDealAt, createWonDeal, moveDeal
from data.deal_test_data import newDeal
from data.quote_api import approveAmount, approveFamily, createQuote, placeOrder


ApiAs = Callable[[str], APIRequestContext]
DealAt = Callable[..., int]


def dashboard(api: APIRequestContext) -> dict:
    response = api.get("/api/dashboard")
    assert response.status == 200, response.text()
    return response.json()


def team(summary: dict, name: str | None) -> dict:
    empty = {
        "team": name, "openDeals": 0, "openValue": 0, "expectedRevenue": 0,
        "wonDeals": 0, "wonValue": 0, "lostDeals": 0, "lostValue": 0, "unknownDeals": 0, "winRate": None,
    }
    return next((item for item in summary["teams"] if item["team"] == name), empty)


def rateOf(part: int, whole: int) -> float | None:
    return float((Decimal(part * 100) / whole).quantize(Decimal("0.1"), ROUND_HALF_UP)) if whole else None


def added(after: dict, before: dict) -> dict:
    return {key: round(after[key] - before[key], 2) for key in after if key not in ("team", "winRate")}


def passed(summary: dict) -> dict[str, tuple[int, int]]:
    return {item["stage"]: (item["deals"], item["advanced"]) for item in summary["stages"]}


def passedMore(after: dict, before: dict) -> dict[str, tuple[int, int]]:
    old = passed(before)
    changes = {stage: (deals - old[stage][0], advanced - old[stage][1]) for stage, (deals, advanced) in passed(after).items()}
    return {stage: change for stage, change in changes.items() if change != (0, 0)}


def waiting(summary: dict) -> dict[str, int]:
    kinds = {item["family"] or item["level"]: item["quotes"] for item in summary["waiting"]["approvals"]}
    return {"all": summary["waiting"]["quotes"]} | kinds


def waitingMore(after: dict, before: dict) -> dict[str, int]:
    now, old = waiting(after), waiting(before)
    changes = {kind: now.get(kind, 0) - old.get(kind, 0) for kind in now | old}
    return {kind: change for kind, change in changes.items() if change}


@pytest.mark.parametrize(
    ("name", "username"),
    [("관리자", "Admin"), ("PM", "D. Yoon"), ("팀이 있는 영업사원", "Y. Jung"), ("팀이 없는 영업사원", "J. Kim")],
    ids=["admin", "pm", "sales-with-team", "sales-without-team"],
)
def test_numbers_match_visible_deals(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: DealAt, name: str, username: str,
) -> None:
    """대시보드의 매출은 보드에서 볼 수 있는 거래를 직접 더한 값과 같다: {name}"""
    for owner, stage in (("Y. Jung", "ACCESS"), ("m. han", "CLOSED"), ("S. Lee", "AWARD"), ("J. Kim", "CLOSED"), ("Unknown", "ACCESS")):
        dealAt(newDeal(owner=owner, value=33_333, probability=35), stage)
    createWonDeal(apiRequestContext, newDeal(owner="M. Han", value=11_111))
    teams = {item["username"].lower(): item["team"] for item in apiRequestContext.get("/api/users").json()}
    deals = apiAs(username).get("/api/deals").json()
    visible = [deal for deal in deals if not deal["masked"]]

    def expected(name: str | None, items: list[dict]) -> dict:
        opened = [item for item in items if item["stageCode"] != "CLOSED"]
        closed = [item for item in items if item["stageCode"] == "CLOSED"]
        won, lost = ([item for item in closed if item["outcome"] == outcome] for outcome in ("WON", "LOST"))
        revenue = sum(Decimal(str(item["value"])) * item["probability"] / 100 for item in opened)
        return {
            "team": name, "openDeals": len(opened), "openValue": sum(item["value"] for item in opened),
            "expectedRevenue": float(Decimal(revenue).quantize(Decimal("0.01"), ROUND_HALF_UP)),
            "wonDeals": len(won), "wonValue": sum(item["value"] for item in won),
            "lostDeals": len(lost), "lostValue": sum(item["value"] for item in lost),
            "unknownDeals": len(closed) - len(won) - len(lost), "winRate": rateOf(len(won), len(won) + len(lost)),
        }

    summary = dashboard(apiAs(username))

    names = [name for name in ("PACKAGING", "SAFETY", "AUTOMATION", "ENERGY", None)
             if any(teams.get(deal["owner"].lower()) == name for deal in visible)]
    assert summary["total"] == expected(None, visible)
    assert summary["teams"] == [
        expected(name, [deal for deal in visible if teams.get(deal["owner"].lower()) == name]) for name in names]
    lost = [deal for deal in visible if deal["outcome"] == "LOST"]
    assert {item["reason"]: (item["deals"], item["value"]) for item in summary["lossReasons"]} == {
        reason: (len(values), sum(values)) for reason in {deal["lossReason"] for deal in lost}
        for values in [[deal["value"] for deal in lost if deal["lossReason"] == reason]]}
    assert summary["partial"] is (len(visible) < len(deals))


def test_open_won_and_lost_deals_are_counted_separately(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: DealAt,
) -> None:
    """예상 매출은 진행 중인 거래의 금액에 확률을 곱하고, 수주와 실주한 거래의 금액은 따로 센다"""
    pm = apiAs("D. Yoon")
    before = dashboard(pm)
    dealAt(newDeal(owner="S. Lee", value=100_001, probability=35))
    dealAt(newDeal(owner="S. Lee", value=20_000), "AWARD")
    dealAt(newDeal(owner="S. Lee", value=7_000), "CLOSED")
    createWonDeal(apiRequestContext, newDeal(owner="S. Lee", value=9_000))

    after = dashboard(pm)

    change = {
        "openDeals": 2, "openValue": 120_001, "expectedRevenue": 50_000.35,
        "wonDeals": 1, "wonValue": 9_000, "lostDeals": 1, "lostValue": 7_000, "unknownDeals": 0,
    }
    assert added(team(after, "AUTOMATION"), team(before, "AUTOMATION")) == change
    assert added(after["total"], before["total"]) == change
    assert team(after, "ENERGY") == team(before, "ENERGY")


@pytest.mark.parametrize(
    ("name", "viewer", "owner"),
    [
        ("다른 팀의 거래", "Y. Jung", "S. Lee"),
        ("팀이 없는 담당자의 거래", "Y. Jung", "J. Kim"),
        ("똑같이 팀이 없는 담당자의 거래", "J. Kim", "C. Park"),
        ("등록되지 않은 담당자의 거래", "J. Kim", "Unknown"),
    ],
    ids=["other-team", "owner-without-team", "both-without-team", "unknown-owner"],
)
def test_hidden_deal_never_changes_any_number(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, name: str, viewer: str, owner: str,
) -> None:
    """볼 수 없는 거래가 생기거나 바뀌어도 영업사원의 대시보드는 그대로다: {name}"""
    api = apiAs(viewer)
    dashboard(api)
    # 가려진 거래가 하나도 없던 DB에서도 partial이 같도록 먼저 하나를 만든다.
    createQuote(apiRequestContext, newDeal(owner=owner), "PKG-100", 1)
    before = dashboard(api)
    seen = dashboard(apiRequestContext)

    quote = createQuote(apiRequestContext, newDeal(owner=owner, value=987_654), "AUT-200", 60)
    assert dashboard(api) == before
    assert moveDeal(apiRequestContext, quote["dealId"], "next").status == 200
    assert approveFamily(apiAs("S. Lee"), quote["id"], "AUTOMATION").status == 200

    hidden = createDealAt(apiRequestContext, newDeal(owner=owner, value=765_432), "ACCESS")
    assert closeDeal(apiRequestContext, hidden, "LOST", "SCHEDULE").status == 200
    createWonDeal(apiRequestContext, newDeal(owner=owner, value=654_321))

    assert dashboard(api) == before
    assert before["partial"] is True
    assert dashboard(apiRequestContext) != seen


def test_teammate_deal_is_counted_for_sales(apiAs: ApiAs, dealAt: DealAt) -> None:
    """영업사원의 대시보드에는 본인과 같은 팀의 거래가 들어가고 다른 팀의 줄은 없다"""
    api = apiAs("Y. Jung")
    before = dashboard(api)
    dealAt(newDeal(owner="M. Han", value=5_000), "CLOSED")

    after = dashboard(api)

    assert added(team(after, "ENERGY"), team(before, "ENERGY"))["lostValue"] == 5_000
    assert [item["team"] for item in after["teams"]] == ["ENERGY"]


def test_team_change_moves_revenue(apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: DealAt) -> None:
    """담당자가 팀을 옮기면 그 거래의 매출도 새 팀으로 옮겨진다"""
    username = f"QA Seller {uuid4().hex[:8]}"
    created = apiRequestContext.post("/api/users", data={"username": username, "password": "password123"})
    assert created.status == 201
    dealAt(newDeal(owner=username, value=4_000))
    before = dashboard(apiRequestContext)

    assert apiRequestContext.patch(
        f"/api/users/{created.json()['id']}/assignment", data={"jobLevel": "SALES", "team": "SAFETY"}).status == 200

    after = dashboard(apiRequestContext)
    assert added(team(after, "SAFETY"), team(before, "SAFETY"))["openValue"] == 4_000
    assert added(team(after, None), team(before, None))["openValue"] == -4_000
    assert after["total"] == before["total"]


def test_conversion_counts_stages_a_deal_passed(apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: DealAt) -> None:
    """전환율은 거친 단계마다 세고, 되돌려도 한 번 넘어간 단계는 넘어간 것으로 센다"""
    pm = apiAs("D. Yoon")
    before = dashboard(pm)
    dealId = dealAt(newDeal(), "GO_NO_GO")
    reached = {"REGISTRATION": (1, 1), "ACCESS": (1, 1), "GO_NO_GO": (1, 0)}
    assert passedMore(dashboard(pm), before) == reached

    for _ in range(2):
        assert moveDeal(apiRequestContext, dealId, "back").status == 200
    assert passedMore(dashboard(pm), before) == reached



def test_win_counts_as_conversion_even_after_reopening(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """수주한 거래는 Award를 넘어간 것으로 세고, 종료를 되돌려도 그대로다"""
    pm = apiAs("D. Yoon")
    before = dashboard(pm)
    dealId = createWonDeal(apiRequestContext, newDeal())
    reached = dict.fromkeys(("REGISTRATION", "ACCESS", "GO_NO_GO", "AWARD"), (1, 1))
    assert passedMore(dashboard(pm), before) == reached

    assert moveDeal(apiRequestContext, dealId, "back").status == 200
    assert passedMore(dashboard(pm), before) == reached


@pytest.mark.parametrize("stage", ["REGISTRATION", "ACCESS", "GO_NO_GO", "AWARD"])
def test_lost_deal_stops_at_the_stage_it_was_lost(
    apiAs: ApiAs, apiRequestContext: APIRequestContext, dealAt: DealAt, stage: str,
) -> None:
    """실주는 전환율에서 다음 단계로 간 것으로 세지 않는다: {stage}"""
    pm = apiAs("D. Yoon")
    dealId = dealAt(newDeal(), stage)
    before = dashboard(pm)

    assert closeDeal(apiRequestContext, dealId, "LOST", "OTHER").status == 200

    assert passedMore(dashboard(pm), before) == {}


def test_deal_started_at_access_did_not_pass_registration(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """접근 단계에서 시작한 거래는 등록 단계의 전환율에 넣지 않는다"""
    pm = apiAs("D. Yoon")
    before = dashboard(pm)
    created = pm.post("/api/deals", data=newDeal(stage="ACCESS").apiPayload())
    assert created.status == 201

    try:
        assert passedMore(dashboard(pm), before) == {"ACCESS": (1, 0)}
    finally:
        assert apiRequestContext.delete(f"/api/deals/{created.json()['id']}").status == 204


def test_conversion_rate_is_percent_of_passed_deals(apiAs: ApiAs, dealAt: DealAt) -> None:
    """전환율은 거친 거래 중 다음 단계로 간 거래의 백분율이다"""
    dealAt(newDeal())
    dealAt(newDeal(), "GO_NO_GO")

    for item in dashboard(apiAs("D. Yoon"))["stages"]:
        assert 0 <= item["advanced"] <= item["deals"]
        if item["deals"]:
            rate = Decimal(item["advanced"] * 100) / item["deals"]
            assert item["rate"] == float(rate.quantize(Decimal("0.1"), ROUND_HALF_UP))
        else:
            assert item["rate"] is None


def test_waiting_quotes_follow_approval_and_order(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """승인 대기는 필요한 승인마다 세고, 모두 승인하면 빠진다"""
    pm = apiAs("D. Yoon")
    before = dashboard(pm)
    placeOrder(apiRequestContext, createQuote(apiRequestContext, newDeal(), "PKG-100", 1)["id"])
    createQuote(apiRequestContext, newDeal(), "PKG-100", 1)
    assert waitingMore(dashboard(pm), before) == {}

    quote = createQuote(apiRequestContext, newDeal(), "ENE-300", 6)
    assert quote["total"] == 53_400
    assert waitingMore(dashboard(pm), before) == {"all": 1, "ENERGY": 1, "PM": 1}

    assert approveAmount(pm, quote["id"]).status == 200
    assert waitingMore(dashboard(pm), before) == {"all": 1, "ENERGY": 1}

    assert approveFamily(apiAs("Y. Jung"), quote["id"], "ENERGY").status == 200
    assert waitingMore(dashboard(pm), before) == {}


def test_waiting_quotes_leave_out_lost_deals(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """실주한 거래의 견적은 승인 대기에 세지 않고, 되돌리면 다시 센다"""
    pm = apiAs("D. Yoon")
    before = dashboard(pm)
    quote = createQuote(apiRequestContext, newDeal(), "ENE-300", 6)
    assert waitingMore(dashboard(pm), before) == {"all": 1, "ENERGY": 1, "PM": 1}

    assert closeDeal(apiRequestContext, quote["dealId"], "LOST", "BUDGET").status == 200
    assert waitingMore(dashboard(pm), before) == {}

    assert moveDeal(apiRequestContext, quote["dealId"], "back").status == 200
    assert waitingMore(dashboard(pm), before) == {"all": 1, "ENERGY": 1, "PM": 1}


def test_approving_team_does_not_see_other_teams_quotes_in_count(apiAs: ApiAs, apiRequestContext: APIRequestContext) -> None:
    """제품군을 승인하는 영업사원에게 다른 팀 견적이 보여도 대시보드에는 세지 않는다"""
    api = apiAs("Y. Jung")
    before = dashboard(api)
    quote = createQuote(apiRequestContext, newDeal(owner="S. Lee"), "ENE-300", 6)

    assert quote["id"] in [item["quoteId"] for item in api.get("/api/quotes/pending-approvals").json()]
    assert waiting(dashboard(api)) == waiting(before)
