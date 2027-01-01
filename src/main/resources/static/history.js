// 누가 언제 무엇을 바꿨는지 보여주는 화면. app.js, close.js, quotes.js, users.js, customers.js의 함수와 번역을 함께 쓴다.
const historyTranslations = {
  en: {
    changeHistory: "Change history",
    history: "History",
    historyFor: (company) => `${company} history`,
    noHistory: "No history yet",
    loadMore: "Load more",
    emptyValue: "(empty)",
    historyLine: (time, actor) => `${time} · ${actor}`,
    historyActions: {
      DEAL_CREATED: "Deal created",
      DEAL_UPDATED: "Deal edited",
      DEAL_MOVED: "Stage changed",
      DEAL_WON: "Closed as won",
      DEAL_LOST: "Closed as lost",
      DEAL_DELETED: "Deal deleted",
      FILE_UPLOADED: "File uploaded",
      FILE_DELETED: "File deleted",
      QUOTE_CREATED: "Quote created",
      QUOTE_APPROVED: "Products approved",
      QUOTE_APPROVED_WITH_TEST_KEY: "Products approved with a test key",
      QUOTE_AMOUNT_APPROVED: "Quote amount approved",
      ORDER_PLACED: "Order placed",
      CUSTOMER_RENAMED: "Customer renamed or merged",
      CUSTOMER_DETAILS_CHANGED: "Customer details changed",
      USER_CREATED: "User created",
      USER_ASSIGNED: "Level or team changed",
      PASSWORD_CHANGED: "Password changed",
      PASSWORD_RESET: "Password reset",
    },
    historyFields: { quote: "Quote", total: "Total", order: "Order", family: "Product family", fileName: "File" },
  },
  ko: {
    changeHistory: "변경 이력",
    history: "이력",
    historyFor: (company) => `${company} 이력`,
    noHistory: "아직 이력이 없습니다",
    loadMore: "더 보기",
    emptyValue: "(없음)",
    historyLine: (time, actor) => `${time} · ${actor}`,
    historyActions: {
      DEAL_CREATED: "거래 등록",
      DEAL_UPDATED: "거래 수정",
      DEAL_MOVED: "단계 이동",
      DEAL_WON: "수주 확정으로 종료",
      DEAL_LOST: "실주로 종료",
      DEAL_DELETED: "거래 삭제",
      FILE_UPLOADED: "파일 올림",
      FILE_DELETED: "파일 삭제",
      QUOTE_CREATED: "견적 작성",
      QUOTE_APPROVED: "제품군 승인",
      QUOTE_APPROVED_WITH_TEST_KEY: "테스트 키로 제품군 승인",
      QUOTE_AMOUNT_APPROVED: "견적 금액 승인",
      ORDER_PLACED: "주문",
      CUSTOMER_RENAMED: "고객사 이름 변경·합치기",
      CUSTOMER_DETAILS_CHANGED: "고객사 정보 변경",
      USER_CREATED: "사용자 생성",
      USER_ASSIGNED: "직급·팀 변경",
      PASSWORD_CHANGED: "비밀번호 변경",
      PASSWORD_RESET: "비밀번호 초기화",
    },
    historyFields: { quote: "견적", total: "합계", order: "주문", family: "제품군", fileName: "파일" },
  },
  ja: {
    changeHistory: "変更履歴",
    history: "履歴",
    historyFor: (company) => `${company} の履歴`,
    noHistory: "履歴はまだありません",
    loadMore: "さらに表示",
    emptyValue: "(なし)",
    historyLine: (time, actor) => `${time} · ${actor}`,
    historyActions: {
      DEAL_CREATED: "商談を登録",
      DEAL_UPDATED: "商談を編集",
      DEAL_MOVED: "段階を変更",
      DEAL_WON: "受注確定で終了",
      DEAL_LOST: "失注で終了",
      DEAL_DELETED: "商談を削除",
      FILE_UPLOADED: "ファイルを追加",
      FILE_DELETED: "ファイルを削除",
      QUOTE_CREATED: "見積を作成",
      QUOTE_APPROVED: "製品群を承認",
      QUOTE_APPROVED_WITH_TEST_KEY: "テストキーで製品群を承認",
      QUOTE_AMOUNT_APPROVED: "見積金額を承認",
      ORDER_PLACED: "注文",
      CUSTOMER_RENAMED: "顧客名の変更・統合",
      CUSTOMER_DETAILS_CHANGED: "顧客情報を変更",
      USER_CREATED: "ユーザーを作成",
      USER_ASSIGNED: "役職・チームを変更",
      PASSWORD_CHANGED: "パスワードを変更",
      PASSWORD_RESET: "パスワードを初期化",
    },
    historyFields: { quote: "見積", total: "合計", order: "注文", family: "製品群", fileName: "ファイル" },
  },
};
Object.entries(historyTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const historyDialog = document.querySelector("#historyDialog");
const historyList = document.querySelector("#historyList");
const historyError = document.querySelector("#historyError");
const moreHistoryButton = document.querySelector("#moreHistoryButton");
let historyDealId = null;
let lastHistoryId = null;
let historyRequest = 0;

// 저장된 값은 코드와 숫자라서 항목에 맞게 바꿔 보여준다.
const historyValues = {
  stage: (value) => t(`stages.${value}.name`),
  outcome: (value) => t(`outcomes.${value}`),
  lossReason: (value) => t(`lossReasons.${value}`),
  priority: (value) => t(`priorities.${value}`),
  value: (value) => formatCurrency(Number(value)),
  total: (value) => formatCurrency(Number(value)),
  probability: (value) => `${value}%`,
  closeDate: (value) => formatDate(new Date(`${value}T00:00:00`)),
  jobLevel: (value) => t(`jobLevelNames.${value}`),
  team: (value) => t(`families.${value}`),
  family: (value) => t(`families.${value}`),
  quote: (value) => `#${value}`,
};

function historyValue(field, value) {
  if (value === null) return t("emptyValue");
  return historyValues[field] ? historyValues[field](value) : value;
}

function historyFieldName(field) {
  return t("historyFields")[field] || t(field);
}

function formatDateTime(value) {
  return new Intl.DateTimeFormat(getLocale(), { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function renderHistory(item) {
  const card = make("article", "quote-card history-card");
  const title = make("h3", "", t(`historyActions.${item.action}`));
  const line = make("p", "deal-meta", t("historyLine")(formatDateTime(item.occurredAt), item.actor));
  card.append(title, line);
  if (historyDealId === null) card.append(make("p", "", item.subject));
  const changes = make("ul");
  item.changes.forEach(({ field, before, after }) => {
    const text = before === null ? historyValue(field, after)
      : `${historyValue(field, before)} → ${historyValue(field, after)}`;
    changes.append(make("li", "", `${historyFieldName(field)}: ${text}`));
  });
  if (item.changes.length) card.append(changes);
  return card;
}

function openHistory(deal) {
  historyDealId = deal?.id ?? null;
  lastHistoryId = null;
  document.querySelector("#historyDialogTitle").textContent = deal ? t("historyFor")(deal.company) : t("changeHistory");
  historyList.replaceChildren();
  moreHistoryButton.hidden = true;
  historyDialog.showModal();
  loadHistory();
}

async function loadHistory() {
  const current = ++historyRequest;
  historyError.hidden = true;
  moreHistoryButton.disabled = true;
  const params = new URLSearchParams();
  if (historyDealId !== null) params.set("dealId", historyDealId);
  if (lastHistoryId !== null) params.set("before", lastHistoryId);
  try {
    const { items, hasMore } = await request(`/api/history?${params}`);
    if (current !== historyRequest) return;
    const cards = items.map(renderHistory);
    historyList.append(...cards);
    if (lastHistoryId !== null && cards.length) {
      cards[0].tabIndex = -1;
      cards[0].focus();
    }
    if (!historyList.children.length) historyList.append(make("div", "empty", t("noHistory")));
    lastHistoryId = items.at(-1)?.id ?? lastHistoryId;
    moreHistoryButton.hidden = !hasMore;
  } catch (error) {
    if (current !== historyRequest) return;
    historyError.textContent = error.message;
    historyError.hidden = false;
  } finally {
    if (current === historyRequest) moreHistoryButton.disabled = false;
  }
}

moreHistoryButton.addEventListener("click", loadHistory);
document.querySelector("#historyButton").addEventListener("click", () => openHistory(null));
document.querySelector("#closeHistoryDialogButton").addEventListener("click", () => historyDialog.close());
