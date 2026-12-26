// 로그인과 로그아웃. 다른 화면이 모두 준비된 뒤 마지막에 실행한다.
const loginForm = document.querySelector("#loginForm");
const loginError = document.querySelector("#loginError");

function startWork(user) {
  currentUser = user;
  document.body.dataset.session = user.role === "ADMIN" ? "admin" : "user";
  applyLanguage();
  loadDeals().catch(showLoadError);
  refreshPendingApprovals();
}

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
  } catch (error) {
    showLogin(error.message);
  } finally {
    button.disabled = false;
  }
});

document.querySelector("#logoutButton").addEventListener("click", async () => {
  try {
    await request("/api/session", { method: "DELETE" });
    location.reload();
  } catch (error) {
    alert(error.message);
  }
});

// 로그인한 적이 없으면 401이 온다. 그때는 안내 없이 로그인 화면만 보여준다.
fetch("/api/session").then(async (response) => {
  if (response.ok) startWork(await response.json());
  else showLogin(response.status === 401 ? "" : t("loadError"));
}).catch(() => showLogin(t("loadError")));
