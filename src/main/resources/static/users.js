// 관리자가 사용자의 직급과 팀을 지정하는 화면. app.js와 quotes.js의 함수를 함께 쓴다.
const userTranslations = {
  en: {
    users: "Users",
    jobLevel: "Level",
    team: "Team",
    noTeam: "No team",
    save: "Save",
    saved: "Saved",
    jobLevelNames: { SALES: "Sales", PM: "PM", TEAM_LEAD: "Team lead", C_LEVEL: "C-level" },
  },
  ko: {
    users: "사용자 관리",
    jobLevel: "직급",
    team: "팀",
    noTeam: "팀 없음",
    save: "저장",
    saved: "저장했습니다",
    jobLevelNames: { SALES: "영업사원", PM: "PM", TEAM_LEAD: "팀장", C_LEVEL: "C레벨" },
  },
  ja: {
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

async function openUsers() {
  userList.replaceChildren();
  userDialog.showModal();
  try {
    const users = await request("/api/users/list", { method: "POST", body: JSON.stringify(credentials()) });
    userList.replaceChildren(...users.map(renderUser));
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
        body: JSON.stringify({ jobLevel: jobLevel.value, team: team.value || null, ...credentials() }),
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
