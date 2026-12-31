// 팀별 매출, 단계별 전환율, 승인 대기 화면. app.js, close.js, quotes.js, users.js의 함수와 번역을 함께 쓴다.
const dashboardTranslations = {
  en: {
    dashboard: "Dashboard",
    dashboardPartial: "Only deals you can see are counted. Other teams' deals are not included in any number.",
    revenueByTeam: "Revenue by team",
    revenueHint: "Expected revenue is the value of deals not yet closed, multiplied by their probability.",
    openDeals: "Open deals",
    openValue: "Open value",
    expectedRevenue: "Expected revenue",
    results: "Won and lost",
    resultsHint: "Win rate is won deals divided by won and lost deals.",
    unknownDeals: (count) => `Closed deals without a result are left out of the win rate: ${count}`,
    wonDeals: "Won",
    wonValue: "Won value",
    lostDeals: "Lost",
    lostValue: "Lost value",
    winRate: "Win rate",
    lossReasonSummary: "Loss reasons",
    allTeams: "Total",
    stageConversion: "Stage conversion",
    conversionHint: "Of the deals that passed each stage, how many went further. Deals still at the stage or lost there count as not moved on.",
    dealsAtStage: "Deals",
    dealsAdvanced: "Moved on",
    conversionRate: "Conversion",
    waitingApprovals: "Waiting for approval",
    waitingQuotes: (count) => `${count} quotes are waiting for approval.`,
    waitingHint: "A quote that needs both product and amount approval is counted in each row.",
    approver: "Approver",
    levelAndAbove: (level) => `${level} or above (amount)`,
    quoteCount: "Quotes",
    noVisibleDeals: "No deals to show",
  },
  ko: {
    dashboard: "실적",
    dashboardPartial: "볼 수 있는 거래만 계산했습니다. 다른 팀의 거래는 어떤 숫자에도 들어 있지 않습니다.",
    revenueByTeam: "팀별 매출",
    revenueHint: "예상 매출은 종료되지 않은 거래의 금액에 확률을 곱한 값입니다.",
    openDeals: "진행 중",
    openValue: "진행 중 금액",
    expectedRevenue: "예상 매출",
    results: "수주와 실주",
    resultsHint: "수주율은 수주 확정과 실주 거래 중 수주 확정의 비율입니다.",
    unknownDeals: (count) => `결과가 없는 종료 거래는 수주율에서 뺐습니다: ${count}건`,
    wonDeals: "수주 확정",
    wonValue: "수주 확정 금액",
    lostDeals: "실주",
    lostValue: "실주 금액",
    winRate: "수주율",
    lossReasonSummary: "실주 이유별",
    allTeams: "합계",
    stageConversion: "단계별 전환율",
    conversionHint: "그 단계를 거친 거래 중 다음 단계로 간 비율입니다. 아직 그 단계에 있거나 그 단계에서 실주한 거래는 넘어가지 않은 것으로 셉니다.",
    dealsAtStage: "거친 거래",
    dealsAdvanced: "넘어간 거래",
    conversionRate: "전환율",
    waitingApprovals: "승인 대기",
    waitingQuotes: (count) => `견적 ${count}건이 승인을 기다립니다.`,
    waitingHint: "제품과 금액 승인이 모두 필요한 견적은 양쪽에 셉니다.",
    approver: "승인할 사람",
    levelAndAbove: (level) => `${level} 이상 (금액)`,
    quoteCount: "견적",
    noVisibleDeals: "보여줄 거래가 없습니다",
  },
  ja: {
    dashboard: "実績",
    dashboardPartial: "閲覧できる商談だけを集計しています。他チームの商談はどの数字にも含まれません。",
    revenueByTeam: "チーム別売上",
    revenueHint: "売上見込みは、終了していない商談の金額に確度を掛けた値です。",
    openDeals: "進行中",
    openValue: "進行中の金額",
    expectedRevenue: "売上見込み",
    results: "受注と失注",
    resultsHint: "受注率は、受注確定と失注の商談のうち受注確定の割合です。",
    unknownDeals: (count) => `結果のない終了商談は受注率に含めていません: ${count}件`,
    wonDeals: "受注確定",
    wonValue: "受注確定の金額",
    lostDeals: "失注",
    lostValue: "失注金額",
    winRate: "受注率",
    lossReasonSummary: "失注理由別",
    allTeams: "合計",
    stageConversion: "段階別の転換率",
    conversionHint: "その段階を通った商談のうち、次へ進んだ割合です。まだその段階にある商談と、その段階で失注した商談は進んでいないものとして数えます。",
    dealsAtStage: "通過した商談",
    dealsAdvanced: "進んだ商談",
    conversionRate: "転換率",
    waitingApprovals: "承認待ち",
    waitingQuotes: (count) => `見積 ${count} 件が承認を待っています。`,
    waitingHint: "製品と金額の両方の承認が必要な見積は、それぞれに数えます。",
    approver: "承認者",
    levelAndAbove: (level) => `${level}以上（金額）`,
    quoteCount: "見積",
    noVisibleDeals: "表示する商談がありません",
  },
};
Object.entries(dashboardTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const dashboardDialog = document.querySelector("#dashboardDialog");
const dashboardContent = document.querySelector("#dashboardContent");
const dashboardError = document.querySelector("#dashboardError");
let dashboardRequest = 0;

// 행마다 첫 칸은 이름이다. 모바일에서는 머리글 대신 칸마다 항목 이름을 붙인다.
// display를 바꾸면 표의 역할이 사라지는 브라우저가 있어 role을 직접 적는다.
function makeTable(label, headers, rows, total) {
  const table = make("table");
  table.setAttribute("role", "table");
  table.setAttribute("aria-label", label);
  const row = ([name, ...values]) => {
    const tr = make("tr");
    tr.setAttribute("role", "row");
    const th = make("th", "", name);
    th.scope = "row";
    th.setAttribute("role", "rowheader");
    tr.append(th, ...values.map((value, index) => {
      const td = make("td", "", value);
      td.setAttribute("role", "cell");
      td.dataset.label = headers[index + 1];
      return td;
    }));
    return tr;
  };
  const group = (tag, items) => {
    const element = make(tag);
    element.setAttribute("role", "rowgroup");
    element.append(...items);
    return element;
  };
  const head = make("tr");
  head.setAttribute("role", "row");
  head.append(...headers.map((text) => {
    const th = make("th", "", text);
    th.scope = "col";
    th.setAttribute("role", "columnheader");
    return th;
  }));
  table.append(group("thead", [head]), group("tbody", rows.map(row)));
  if (total) table.append(group("tfoot", [row(total)]));
  return table;
}

function makeSection(title, ...children) {
  const section = make("section");
  section.append(make("h3", "", title), ...children);
  return section;
}

function teamLabel(sales) {
  return sales.team ? t(`families.${sales.team}`) : t("noTeam");
}

function salesRow(name, sales) {
  return [name, sales.openDeals, formatCurrency(sales.openValue), formatCurrency(sales.expectedRevenue)];
}

function resultRow(name, sales) {
  return [name, sales.wonDeals, formatCurrency(sales.wonValue), sales.lostDeals, formatCurrency(sales.lostValue),
    formatRate(sales.winRate)];
}

function formatRate(rate) {
  return rate === null ? "-" : `${rate}%`;
}

function renderDashboard({ partial, total, teams, lossReasons, stages: conversions, waiting }) {
  const sections = [];
  if (partial) sections.push(make("p", "form-hint", t("dashboardPartial")));
  sections.push(makeSection(t("revenueByTeam"), ...(teams.length ? [
    make("p", "form-hint", t("revenueHint")),
    makeTable(t("revenueByTeam"),
      [t("team"), t("openDeals"), t("openValue"), t("expectedRevenue")],
      teams.map((sales) => salesRow(teamLabel(sales), sales)),
      salesRow(t("allTeams"), total)),
  ] : [make("div", "empty", t("noVisibleDeals"))])));
  if (teams.length) {
    sections.push(makeSection(t("results"),
      make("p", "form-hint", t("resultsHint")),
      ...(total.unknownDeals ? [make("p", "form-hint", t("unknownDeals")(total.unknownDeals))] : []),
      makeTable(t("results"),
        [t("team"), t("wonDeals"), t("wonValue"), t("lostDeals"), t("lostValue"), t("winRate")],
        teams.map((sales) => resultRow(teamLabel(sales), sales)),
        resultRow(t("allTeams"), total))));
  }
  if (lossReasons.length) {
    sections.push(makeSection(t("lossReasonSummary"),
      makeTable(t("lossReasonSummary"), [t("lossReason"), t("lostDeals"), t("lostValue")],
        lossReasons.map(({ reason, deals: count, value }) => [t(`lossReasons.${reason}`), count, formatCurrency(value)]))));
  }
  sections.push(makeSection(t("stageConversion"),
    make("p", "form-hint", t("conversionHint")),
    makeTable(t("stageConversion"),
      [t("stage"), t("dealsAtStage"), t("dealsAdvanced"), t("conversionRate")],
      conversions.map(({ stage, deals: count, advanced, rate }) => [
        `${t(`stages.${stage}.name`)} → ${t(`stages.${stages[stages.findIndex((item) => item.code === stage) + 1].code}.name`)}`,
        count, advanced, formatRate(rate),
      ]))));
  sections.push(makeSection(t("waitingApprovals"),
    make("p", "", t("waitingQuotes")(waiting.quotes)),
    ...(waiting.approvals.length ? [
      make("p", "form-hint", t("waitingHint")),
      makeTable(t("waitingApprovals"), [t("approver"), t("quoteCount")],
        waiting.approvals.map(({ family, level, quotes }) => [
          family ? t("teamName")(t(`families.${family}`)) : t("levelAndAbove")(t(`jobLevelNames.${level}`)), quotes,
        ])),
    ] : [])));
  dashboardContent.replaceChildren(...sections);
}

async function openDashboard() {
  const current = ++dashboardRequest;
  dashboardContent.replaceChildren();
  dashboardError.hidden = true;
  dashboardDialog.showModal();
  try {
    const dashboard = await request("/api/dashboard");
    if (current === dashboardRequest) renderDashboard(dashboard);
  } catch (error) {
    if (current !== dashboardRequest) return;
    dashboardError.textContent = error.message;
    dashboardError.hidden = false;
  }
}

document.querySelector("#dashboardButton").addEventListener("click", openDashboard);
document.querySelector("#closeDashboardDialogButton").addEventListener("click", () => dashboardDialog.close());
