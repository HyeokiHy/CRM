import pytest
from playwright.sync_api import APIRequestContext

from data.deal_test_data import newDeal


def test_deals_api_supports_create_read_update_and_delete(
    apiRequestContext: APIRequestContext,
) -> None:
    """영업기회를 등록, 조회, 수정, 삭제할 수 있다"""
    deal = newDeal()
    dealId = None
    try:
        created = apiRequestContext.post("/api/deals", data=deal.apiPayload())
        assert created.status == 201
        createdBody = created.json()
        dealId = createdBody["id"]
        assert createdBody["company"] == deal.company
        assert createdBody["stageCode"] == "REGISTRATION"

        retrieved = apiRequestContext.get(f"/api/deals/{dealId}")
        assert retrieved.status == 200
        assert retrieved.json()["id"] == dealId
        assert retrieved.json()["company"] == deal.company

        updatePayload = deal.apiPayload() | {
            "company": f"{deal.company} Updated",
            "value": 125_000,
            "probability": 20,
        }
        updated = apiRequestContext.put(f"/api/deals/{dealId}", data=updatePayload)
        assert updated.status == 200
        assert updated.json()["company"] == updatePayload["company"]
        assert updated.json()["value"] == 125_000
        assert updated.json()["probability"] == 20

        deleted = apiRequestContext.delete(f"/api/deals/{dealId}")
        assert deleted.status == 204
        notFound = apiRequestContext.get(f"/api/deals/{dealId}")
        assert notFound.status == 404
        assert notFound.json()["message"] == "Deal not found."
        dealId = None
    finally:
        if dealId is not None:
            apiRequestContext.delete(f"/api/deals/{dealId}")


def test_move_api_rejects_registration_without_positive_budget(
    apiRequestContext: APIRequestContext,
) -> None:
    """예산이 0이면 API에서도 Access로 이동할 수 없다"""
    deal = newDeal(value=0)
    created = apiRequestContext.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    dealId = created.json()["id"]

    try:
        moved = apiRequestContext.patch(
            f"/api/deals/{dealId}/move",
            data={"direction": "next", "username": "Admin", "password": "Admin"},
        )
        assert moved.status == 400
        assert moved.json()["message"] == (
            "Registration to Access requires customer information and a budget value."
        )

        retrieved = apiRequestContext.get(f"/api/deals/{dealId}")
        assert retrieved.status == 200
        assert retrieved.json()["stageCode"] == "REGISTRATION"
        assert retrieved.json()["probability"] == 10
    finally:
        apiRequestContext.delete(f"/api/deals/{dealId}")


@pytest.mark.parametrize(
    ("stage", "previousStage", "probability"),
    [
        ("CLOSED", "AWARD", 75),
        ("AWARD", "GO_NO_GO", 25),
        ("GO_NO_GO", "ACCESS", 45),
        ("ACCESS", "REGISTRATION", 10),
        ("REGISTRATION", "REGISTRATION", 10),
    ],
)
def test_move_back_returns_to_previous_stage(
    apiRequestContext: APIRequestContext, stage: str, previousStage: str, probability: int,
) -> None:
    """{stage}에서 되돌리면 {previousStage}, 확률 {probability}%가 된다"""
    created = apiRequestContext.post(
        "/api/deals", data=newDeal(stage=stage, probability=99).apiPayload(),
    )
    assert created.status == 201
    dealId = created.json()["id"]
    try:
        moved = apiRequestContext.patch(
            f"/api/deals/{dealId}/move",
            data={"direction": "back", "username": "J. Kim", "password": "password"},
        )
        assert moved.status == 200
        saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
        assert (saved["stageCode"], saved["probability"]) == (previousStage, probability)
    finally:
        apiRequestContext.delete(f"/api/deals/{dealId}")


@pytest.mark.parametrize(
    ("case", "direction", "password", "status"),
    [("비밀번호가 틀리면", "back", "wrong", 401), ("방향이 잘못되면", "sideways", "password", 400)],
    ids=["wrong-password", "unknown-direction"],
)
def test_rejected_move_keeps_stage(
    apiRequestContext: APIRequestContext, case: str, direction: str, password: str, status: int,
) -> None:
    """{case} 단계 이동을 거부하고 상태를 유지한다"""
    created = apiRequestContext.post(
        "/api/deals", data=newDeal(stage="ACCESS", probability=45).apiPayload(),
    )
    assert created.status == 201
    dealId = created.json()["id"]
    try:
        rejected = apiRequestContext.patch(
            f"/api/deals/{dealId}/move",
            data={"direction": direction, "username": "J. Kim", "password": password},
        )
        assert rejected.status == status
        assert apiRequestContext.get(f"/api/deals/{dealId}").json()["stageCode"] == "ACCESS"
    finally:
        apiRequestContext.delete(f"/api/deals/{dealId}")


@pytest.mark.parametrize(
    ("actor", "username", "password", "status", "stage", "probability"),
    [
        ("담당자", "J. Kim", "password", 200, "AWARD", 75),
        ("관리자", "Admin", "Admin", 200, "AWARD", 75),
        ("다른 사용자", "S. Lee", "password", 403, "CLOSED", 100),
    ],
    ids=["owner", "admin", "other-user"],
)
def test_closed_deal_can_only_be_reopened_by_owner_or_admin(
    apiRequestContext: APIRequestContext,
    actor: str,
    username: str,
    password: str,
    status: int,
    stage: str,
    probability: int,
) -> None:
    """종료된 영업기회 되돌리기: {actor} → {stage}"""
    created = apiRequestContext.post(
        "/api/deals", data=newDeal(owner="J. Kim", stage="CLOSED", probability=100).apiPayload(),
    )
    assert created.status == 201
    dealId = created.json()["id"]
    try:
        moved = apiRequestContext.patch(
            f"/api/deals/{dealId}/move",
            data={"direction": "back", "username": username, "password": password},
        )
        assert moved.status == status
        if status == 403:
            assert moved.json()["message"] == "Only the deal owner or an admin can reopen a Closed deal."
        saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
        assert (saved["stageCode"], saved["probability"]) == (stage, probability)
    finally:
        apiRequestContext.delete(f"/api/deals/{dealId}")


def test_update_cannot_change_stage(apiRequestContext: APIRequestContext) -> None:
    """영업기회 수정으로 단계를 바꿀 수 없고 다른 값도 바뀌지 않는다"""
    deal = newDeal(stage="CLOSED", probability=100)
    created = apiRequestContext.post("/api/deals", data=deal.apiPayload())
    assert created.status == 201
    dealId = created.json()["id"]
    try:
        rejected = apiRequestContext.put(
            f"/api/deals/{dealId}", data=deal.apiPayload() | {"stage": "AWARD", "value": 1},
        )
        assert rejected.status == 400
        assert rejected.json()["message"] == "Stage can only be changed by moving the deal."
        saved = apiRequestContext.get(f"/api/deals/{dealId}").json()
        assert (saved["stageCode"], saved["value"]) == ("CLOSED", deal.value)
    finally:
        apiRequestContext.delete(f"/api/deals/{dealId}")
