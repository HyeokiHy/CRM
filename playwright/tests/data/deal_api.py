from playwright.sync_api import APIRequestContext, APIResponse

from data.deal_test_data import DealTestData


STAGES = ["REGISTRATION", "ACCESS", "GO_NO_GO", "AWARD", "CLOSED"]
ADMIN = {"username": "Admin", "password": "Admin"}


def user(username: str) -> dict[str, str]:
    """기본 데모 사용자의 로그인 정보."""
    return {"username": username, "password": "password"}


def moveDeal(
    api: APIRequestContext, dealId: int, direction: str, actor: dict[str, str] = ADMIN,
) -> APIResponse:
    return api.patch(f"/api/deals/{dealId}/move", data={"direction": direction, **actor})


def createDealAt(api: APIRequestContext, deal: DealTestData, stage: str) -> int:
    """Registration에서 만들고 관리자로 원하는 단계까지 이동한다."""
    created = api.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    dealId = created.json()["id"]
    for _ in range(STAGES.index(stage)):
        moved = moveDeal(api, dealId, "next")
        assert moved.status == 200, moved.text()
    return dealId
