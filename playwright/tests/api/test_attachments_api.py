from collections.abc import Callable

import pytest
from playwright.sync_api import APIRequestContext, APIResponse

from data import file_samples as files
from data.deal_api import ADMIN, user
from data.deal_test_data import newDeal


@pytest.fixture
def dealId(dealAt: Callable[..., int]) -> int:
    return dealAt(newDeal())


def upload(
    api: APIRequestContext, dealId: int, name: str, content: bytes, actor: dict[str, str] = ADMIN,
) -> APIResponse:
    return api.post(f"/api/deals/{dealId}/attachments", multipart={
        **actor, "file": {"name": name, "mimeType": "application/octet-stream", "buffer": content},
    })


def names(api: APIRequestContext, dealId: int) -> list[str]:
    response = api.get(f"/api/deals/{dealId}/attachments")
    assert response.status == 200
    return [item["fileName"] for item in response.json()]


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("견적서.pdf", files.PDF), ("items.csv", files.CSV), ("items.xls", files.XLS), ("items.xlsx", files.XLSX),
        ("intro.ppt", files.PPT), ("intro.pptx", files.PPTX), ("site.jpg", files.JPEG), ("site.JPEG", files.JPEG),
        ("site.png", files.PNG), ("site.gif", files.GIF), ("site.webp", files.WEBP),
    ],
    ids=["pdf", "csv", "xls", "xlsx", "ppt", "pptx", "jpg", "jpeg", "png", "gif", "webp"],
)
def test_allowed_file_round_trip(
    apiRequestContext: APIRequestContext, dealId: int, name: str, content: bytes,
) -> None:
    """허용한 파일은 올린 그대로 다시 받을 수 있다: {name}"""
    created = upload(apiRequestContext, dealId, name, content, user("J. Kim"))

    assert created.status == 201
    body = created.json()
    assert (body["fileName"], body["sizeBytes"], body["uploadedBy"]) == (name, len(content), "J. Kim")
    assert names(apiRequestContext, dealId) == [name]
    downloaded = apiRequestContext.post(f"/api/attachments/{body['id']}/download", data=user("Y. Jung"))
    assert downloaded.status == 200
    assert downloaded.body() == content
    assert downloaded.headers["content-type"] == "application/octet-stream"
    assert downloaded.headers["content-disposition"].startswith("attachment;")
    assert downloaded.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("run.exe", files.EXE), ("page.html", b"<script>alert(1)</script>"), ("logo.svg", b"<svg/>"),
        ("memo.docx", files.office("word/document.xml")), ("macro.xlsm", files.XLSM), ("archive.zip", files.XLSX),
        ("quote.pdf.exe", files.PDF), (".pdf.bat", files.PDF), ("noextension", files.PDF),
        ("renamed.pdf", files.EXE), ("renamed.csv", files.EXE), ("renamed.jpg", files.PNG),
        ("renamed.xlsx", files.PPTX), ("renamed.xls", files.DOC), ("macro.xlsx", files.XLSM),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_other_files_are_rejected(
    apiRequestContext: APIRequestContext, dealId: int, name: str, content: bytes,
) -> None:
    """허용하지 않은 확장자나 확장자만 바꾼 파일은 거부한다: {name}"""
    assert upload(apiRequestContext, dealId, name, content).status == 415
    assert names(apiRequestContext, dealId) == []


def test_file_size_limits(apiRequestContext: APIRequestContext, dealId: int) -> None:
    """파일은 10MB까지 올릴 수 있고 빈 파일은 거부한다"""
    largest = files.PDF.ljust(files.MAX_BYTES, b"\0")

    assert upload(apiRequestContext, dealId, "empty.csv", b"").status == 400
    assert upload(apiRequestContext, dealId, "large.pdf", largest).status == 201
    for extra in (1, 5 * 1024 * 1024):
        rejected = upload(apiRequestContext, dealId, "larger.pdf", largest + bytes(extra))
        assert (rejected.status, rejected.json()["message"]) == (413, "Files can be up to 10 MB.")
    assert names(apiRequestContext, dealId) == ["large.pdf"]


def test_file_name_drops_path(apiRequestContext: APIRequestContext, dealId: int) -> None:
    """파일 이름에 섞인 경로는 저장하지 않는다"""
    assert upload(apiRequestContext, dealId, "../../etc/a.pdf", files.PDF).json()["fileName"] == "a.pdf"
    assert upload(apiRequestContext, dealId, "C:\\temp\\b.pdf", files.PDF).json()["fileName"] == "b.pdf"
    assert upload(apiRequestContext, dealId, "x" * 200 + ".pdf", files.PDF).status == 400


@pytest.mark.parametrize(
    ("name", "actor", "change", "download"),
    [
        ("담당자", user("J. Kim"), True, 200),
        ("관리자", ADMIN, True, 200),
        ("다른 사용자", user("C. Park"), False, 200),
        ("비밀번호가 틀린 관리자", {"username": "Admin", "password": "wrong"}, None, 401),
        ("로그인하지 않은 사용자", {}, None, 400),
    ],
    ids=["owner", "admin", "other-user", "wrong-password", "no-credentials"],
)
def test_attachment_permission(
    apiRequestContext: APIRequestContext,
    dealId: int,
    name: str,
    actor: dict[str, str],
    change: bool | None,
    download: int,
) -> None:
    """첨부 파일 권한: {name}"""
    fileId = upload(apiRequestContext, dealId, "first.pdf", files.PDF).json()["id"]
    refused = 403 if change is False else download

    assert apiRequestContext.post(f"/api/attachments/{fileId}/download", data=actor).status == download
    uploaded = upload(apiRequestContext, dealId, "second.pdf", files.PDF, actor)
    assert uploaded.status == (201 if change else refused)
    deleted = apiRequestContext.delete(f"/api/attachments/{fileId}", data=actor)
    assert deleted.status == (204 if change else refused)
    assert names(apiRequestContext, dealId) == (["second.pdf"] if change else ["first.pdf"])


def test_files_are_deleted_with_deal(apiRequestContext: APIRequestContext, dealId: int) -> None:
    """영업기회를 지우면 첨부 파일도 지워진다"""
    fileId = upload(apiRequestContext, dealId, "a.pdf", files.PDF).json()["id"]

    assert apiRequestContext.delete(f"/api/deals/{dealId}", data=ADMIN).status == 204
    assert apiRequestContext.post(f"/api/attachments/{fileId}/download", data=ADMIN).status == 404
    assert upload(apiRequestContext, dealId, "a.pdf", files.PDF).status == 404
