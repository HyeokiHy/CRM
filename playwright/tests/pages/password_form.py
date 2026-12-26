from playwright.sync_api import Locator, Page


class PasswordForm:
    def __init__(self, page: Page) -> None:
        self.form = page.get_by_role("form", name="Change password")

    def change(self, current: str, new: str, confirm: str | None = None) -> None:
        self.form.get_by_label("Current password").fill(current)
        self.form.get_by_label("New password (8").fill(new)
        self.form.get_by_label("Confirm new password").fill(confirm or new)
        self.form.get_by_role("button", name="Change password").click()

    def error(self) -> Locator:
        return self.form.get_by_role("alert")
