// 관리자가 사용자의 직급과 팀을 지정하는 화면. app.js와 quotes.js의 함수를 함께 쓴다.
const userTranslations = {
  en: {
    initialPassword: "Initial password",
    teamName: (team) => `${team} team`,
    users: "Users",
    jobLevel: "Level",
    team: "Team",
    noTeam: "No team",
    save: "Save",
    saved: "Saved",
    jobLevelNames: { SALES: "Sales", PM: "PM", TEAM_LEAD: "Team lead", C_LEVEL: "C-level" },
  },
  ko: {
    initialPassword: "첫 비밀번호",
    teamName: (team) => `${team} 팀`,
    users: "사용자 관리",
    jobLevel: "직급",
    team: "팀",
    noTeam: "팀 없음",
    save: "저장",
    saved: "저장했습니다",
    jobLevelNames: { SALES: "영업사원", PM: "PM", TEAM_LEAD: "팀장", C_LEVEL: "C레벨" },
  },
  ja: {
    initialPassword: "初期パスワード",
    teamName: (team) => `${team}チーム`,
    users: "ユーザー管理",
    jobLevel: "役職",
    team: "チーム",
    noTeam: "チームなし",
    save: "保存",
    saved: "保存しました",
    jobLevelNames: { SALES: "営業担当", PM: "PM", TEAM_LEAD: "チーム長", C_LEVEL: "経営層" },
  },
};
Object.entries(userTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const userDialog = document.querySelector("#userDialog");
const userList = document.querySelector("#userList");
const createUserForm = document.querySelector("#createUserForm");
const createUserResult = document.querySelector("#createUserResult");

async function loadUsers() {
  userList.replaceChildren(...(await request("/api/users")).map(renderUser));
}

async function openUsers() {
  createUserForm.reset();
  createUserResult.textContent = "";
  userList.replaceChildren();
  userDialog.showModal();
  try {
    await loadUsers();
  } catch (error) {
    userList.replaceChildren(make("p", "quote-error", error.message));
  }
}

function makeSelect(label, options, value) {
  const select = make("select");
  select.setAttribute("aria-label", label);
  options.forEach(([code, text]) => select.append(new Option(text, code)));
  select.value = value;
  return select;
}

function renderUser(user) {
  const row = make("form", "user-row");
  row.setAttribute("aria-label", user.username);
  const jobLevel = makeSelect(t("jobLevel"), Object.entries(t("jobLevelNames")), user.jobLevel);
  const team = makeSelect(t("team"), [["", t("noTeam")], ...Object.entries(t("families"))], user.team || "");
  const save = make("button", "ghost", t("save"));
  const result = make("p", "user-result");
  result.setAttribute("role", "status");
  row.addEventListener("input", () => { result.textContent = ""; });
  row.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    try {
      await request(`/api/users/${user.id}/assignment`, {
        method: "PATCH",
        body: JSON.stringify({ jobLevel: jobLevel.value, team: team.value || null }),
      });
      result.textContent = t("saved");
    } catch (error) {
      result.textContent = error.message;
    } finally {
      save.disabled = false;
    }
  });
  row.append(make("strong", "", user.username), jobLevel, team, save, result);
  return row;
}

document.querySelector("#usersButton").addEventListener("click", openUsers);
document.querySelector("#closeUserDialogButton").addEventListener("click", () => userDialog.close());

createUserForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = createUserForm.querySelector("button");
  button.disabled = true;
  try {
    const created = await request("/api/users", {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(new FormData(createUserForm))),
    });
    createUserForm.reset();
    createUserResult.textContent = t("userCreated")(created.username);
    await loadUsers();
  } catch (error) {
    createUserResult.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
