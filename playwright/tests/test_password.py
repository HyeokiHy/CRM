from uuid import uuid4

from playwright.sync_api import APIRequestContext, Page, expect

from pages.crm_board_page import CrmBoardPage
from pages.login_form import LoginForm
from pages.password_form import PasswordForm


def test_admin_reset_then_user_changes_password(
    page: Page, apiRequestContext: APIRequestContext, crmBoardPage: CrmBoardPage,
) -> None:
    """관리자가 초기화한 임시 비밀번호로 로그인하면 비밀번호를 바꿔야 보드가 보인다"""
    username = f"QA {uuid4().hex[:8]}"
    assert apiRequestContext.post("/api/users", data={"username": username, "password": "initial-1"}).status == 201
    passwordForm = PasswordForm(page)
    pipeline = page.get_by_role("region", name="Deal pipeline")

    page.get_by_role("button", name="Users", exact=True).click()
    row = page.get_by_role("form", name=username)
    assert username in crmBoardPage.alertAfter(lambda: row.get_by_role("button", name="Reset password").click())
    expect(row.get_by_role("status")).to_contain_text("Temporary password: ")
    temporary = row.get_by_role("status").inner_text().split(": ")[1].split(" ")[0]

    # 로그아웃하면 다른 테스트도 쓰는 관리자 세션이 끝나므로 쿠키만 지운다.
    page.context.clear_cookies()
    page.reload()
    LoginForm(page).logIn(username, temporary)
    expect(passwordForm.form).to_contain_text("You are using a temporary password.")
    page.reload()
    expect(passwordForm.form).to_be_visible()
    expect(pipeline).to_be_hidden()

    passwordForm.change(temporary, "changed-1", "changed-2")
    expect(passwordForm.error()).to_have_text("The new passwords do not match.")
    passwordForm.change("wrong-password", "changed-1")
    expect(passwordForm.error()).to_have_text("Current password is incorrect.")
    passwordForm.change(temporary, "changed-1")
    expect(pipeline).to_be_visible()
    expect(crmBoardPage.currentUser()).to_contain_text("Password changed")

    page.get_by_role("button", name="Change password").click()
    expect(passwordForm.form.get_by_text("You are using a temporary password.")).to_be_hidden()
    passwordForm.form.get_by_role("button", name="Cancel").click()
    expect(pipeline).to_be_visible()
