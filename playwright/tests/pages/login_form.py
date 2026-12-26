from playwright.sync_api import Locator, Page


class LoginForm:
    def __init__(self, page: Page) -> None:
        self.form = page.get_by_role("form", name="Log in")

    def submitButton(self) -> Locator:
        return self.form.get_by_role("button", name="Log in", exact=True)

    def logIn(self, username: str, password: str) -> None:
        self.form.get_by_label("User", exact=True).fill(username)
        self.form.get_by_label("Password", exact=True).fill(password)
        self.submitButton().click()

    def error(self) -> Locator:
        return self.form.get_by_role("alert")
