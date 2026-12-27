// 로그인, 로그아웃, 비밀번호 변경. 다른 화면이 모두 준비된 뒤 마지막에 실행한다.
const passwordTranslations = {
  en: {
    changePassword: "Change password",
    passwordChangeRequired: "You are using a temporary password. Set your own to continue.",
    currentPassword: "Current password",
    newPassword: "New password (8 characters or more)",
    confirmPassword: "Confirm new password",
    passwordMismatch: "The new passwords do not match.",
    passwordChanged: "Password changed",
  },
  ko: {
    changePassword: "비밀번호 변경",
    passwordChangeRequired: "임시 비밀번호를 쓰고 있습니다. 계속하려면 비밀번호를 바꿔 주세요.",
    currentPassword: "현재 비밀번호",
    newPassword: "새 비밀번호 (8자 이상)",
    confirmPassword: "새 비밀번호 확인",
    passwordMismatch: "새 비밀번호가 서로 다릅니다.",
    passwordChanged: "비밀번호를 바꿨습니다",
  },
  ja: {
    changePassword: "パスワード変更",
    passwordChangeRequired: "仮パスワードを使用中です。続けるにはパスワードを変更してください。",
    currentPassword: "現在のパスワード",
    newPassword: "新しいパスワード（8文字以上）",
    confirmPassword: "新しいパスワード（確認）",
    passwordMismatch: "新しいパスワードが一致しません。",
    passwordChanged: "パスワードを変更しました",
  },
};
Object.entries(passwordTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const loginForm = document.querySelector("#loginForm");
const loginError = document.querySelector("#loginError");
const passwordForm = document.querySelector("#passwordForm");
const passwordError = document.querySelector("#passwordError");
const leavePasswordButton = document.querySelector("#leavePasswordButton");
const accountMessage = document.querySelector("#accountMessage");

function startWork(user) {
  currentUser = user;
  accountMessage.textContent = "";
  if (user.passwordChangeRequired) {
    showPasswordForm();
    return;
  }
  document.body.dataset.session = user.role === "ADMIN" ? "admin" : "user";
  applyLanguage();
  loadDeals().catch(showLoadError);
  refreshPendingApprovals();
}

// 임시 비밀번호를 쓰고 있으면 바꾸기 전에는 로그아웃만 할 수 있다.
function showPasswordForm() {
  const required = currentUser.passwordChangeRequired;
  passwordForm.reset();
  passwordError.hidden = true;
  document.querySelector("#passwordHint").hidden = !required;
  leavePasswordButton.dataset.i18n = required ? "logOut" : "cancel";
  document.body.dataset.session = "password";
  applyLanguage();
  passwordForm.querySelector("input").focus();
}

function showPasswordError(message) {
  passwordError.textContent = message;
  passwordError.hidden = false;
}

passwordForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const { currentPassword, newPassword, confirmPassword } = Object.fromEntries(new FormData(passwordForm));
  if (newPassword !== confirmPassword) {
    showPasswordError(t("passwordMismatch"));
    return;
  }
  const button = passwordForm.querySelector("button");
  button.disabled = true;
  passwordError.hidden = true;
  try {
    const user = await request("/api/session/password", {
      method: "PUT",
      body: JSON.stringify({ currentPassword, newPassword }),
    });
    passwordForm.reset();
    startWork(user);
    accountMessage.textContent = t("passwordChanged");
    restoreFocus(null, document.querySelector("h1"));
  } catch (error) {
    showPasswordError(error.message);
  } finally {
    button.disabled = false;
    if (!passwordError.hidden) button.focus();
  }
});

document.querySelector("#changePasswordButton").addEventListener("click", showPasswordForm);
leavePasswordButton.addEventListener("click", () => {
  if (currentUser.passwordChangeRequired) {
    logOut();
  } else {
    passwordForm.reset();
    startWork(currentUser);
    document.querySelector("#changePasswordButton").focus();
  }
});

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = loginForm.querySelector("button");
  button.disabled = true;
  loginError.hidden = true;
  try {
    const user = await request("/api/session", {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(new FormData(loginForm))),
    });
    loginForm.reset();
    startWork(user);
    restoreFocus(null, document.querySelector("h1"));
  } catch (error) {
    showLogin(error.message);
  } finally {
    button.disabled = false;
  }
});

async function logOut() {
  try {
    await request("/api/session", { method: "DELETE" });
    location.reload();
  } catch (error) {
    alert(error.message);
  }
}

document.querySelector("#logoutButton").addEventListener("click", logOut);

// 로그인한 적이 없으면 401이 온다. 그때는 안내 없이 로그인 화면만 보여준다.
fetch("/api/session").then(async (response) => {
  if (response.ok) startWork(await response.json());
  else showLogin(response.status === 401 ? "" : t("loadError"));
}).catch(() => showLogin(t("loadError")));
