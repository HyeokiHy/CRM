from playwright.sync_api import APIRequestContext, APIResponse, Playwright


# 기본 데모 사용자의 비밀번호. 나머지는 모두 password다.
PASSWORDS = {"Admin": "Admin"}


def csrfToken(api: APIRequestContext) -> str:
    return next(item["value"] for item in api.storage_state()["cookies"] if item["name"] == "XSRF-TOKEN")


def logIn(api: APIRequestContext, username: str, password: str) -> APIResponse:
    api.get("/api/session")  # CSRF 토큰 쿠키를 받는다.
    return api.post(
        "/api/session", data={"username": username, "password": password}, headers={"X-XSRF-TOKEN": csrfToken(api)},
    )


def openSession(
    playwright: Playwright, baseUrl: str, username: str, password: str | None = None,
) -> APIRequestContext:
    """로그인한 상태로 요청하는 API 클라이언트를 만든다."""
    login = playwright.request.new_context(base_url=baseUrl)
    response = logIn(login, username, password or PASSWORDS.get(username, "password"))
    assert response.status == 200, response.text()
    session = playwright.request.new_context(
        base_url=baseUrl, storage_state=login.storage_state(), extra_http_headers={"X-XSRF-TOKEN": csrfToken(login)},
    )
    login.dispose()
    return session
