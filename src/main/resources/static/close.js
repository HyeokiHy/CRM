// 거래를 수주나 실주로 종료하는 화면. app.js, notifications.js의 함수를 쓴다.
const closeTranslations = {
  en: {
    closeDeal: "Close deal",
    closeDealFor: (company) => `Close ${company}`,
    outcome: "Result",
    outcomes: { WON: "Won", LOST: "Lost" },
    noOutcome: "No result",
    wonHint: "Only an Award deal with an order can be closed as won. A deal with an order cannot be closed as lost.",
    lossReason: "Loss reason",
    chooseLossReason: "Choose a reason",
    lossReasons: { PRICE: "Price", COMPETITOR: "Competitor", BUDGET: "Budget", SCHEDULE: "Schedule", OTHER: "Other" },
    dealClosed: (company, outcome) => `${company} closed: ${outcome}.`,
  },
  ko: {
    closeDeal: "종료",
    closeDealFor: (company) => `${company} 종료`,
    outcome: "결과",
    outcomes: { WON: "수주 확정", LOST: "실주" },
    noOutcome: "결과 미확인",
    wonHint: "수주 확정은 수주 단계이고 주문이 있을 때만 고를 수 있습니다. 주문이 있는 거래는 실주로 종료할 수 없습니다.",
    lossReason: "실주 이유",
    chooseLossReason: "이유를 고르세요",
    lossReasons: { PRICE: "가격", COMPETITOR: "경쟁사", BUDGET: "예산", SCHEDULE: "일정", OTHER: "기타" },
    dealClosed: (company, outcome) => `${company} 거래를 종료했습니다: ${outcome}`,
  },
  ja: {
    closeDeal: "終了",
    closeDealFor: (company) => `${company} の商談を終了`,
    outcome: "結果",
    outcomes: { WON: "受注確定", LOST: "失注" },
    noOutcome: "結果未確認",
    wonHint: "受注確定は、受注ステージで注文がある場合だけ選べます。注文がある商談は失注で終了できません。",
    lossReason: "失注理由",
    chooseLossReason: "理由を選択",
    lossReasons: { PRICE: "価格", COMPETITOR: "競合", BUDGET: "予算", SCHEDULE: "日程", OTHER: "その他" },
    dealClosed: (company, outcome) => `${company} の商談を終了しました: ${outcome}`,
  },
};
Object.entries(closeTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const closeDealDialog = document.querySelector("#closeDealDialog");
const closeDealForm = document.querySelector("#closeDealForm");
const closeDealError = document.querySelector("#closeDealError");
let closingDeal = null;

function outcomeName({ outcome, lossReason }) {
  if (!outcome) return t("noOutcome");
  return [t(`outcomes.${outcome}`), lossReason && t(`lossReasons.${lossReason}`)].filter(Boolean).join(" · ");
}

function updateCloseDealForm() {
  const lost = closeDealForm.elements.outcome.value === "LOST";
  document.querySelector("#lossReasonField").hidden = !lost;
  closeDealForm.elements.lossReason.required = lost;
}

function openCloseDeal(deal) {
  closingDeal = deal;
  closeDealForm.reset();
  closeDealError.hidden = true;
  document.querySelector("#closeDealTitle").textContent = t("closeDealFor")(deal.company);
  closeDealForm.querySelector("[value=WON]").disabled = deal.stageCode !== "AWARD";
  updateCloseDealForm();
  closeDealDialog.showModal();
}

closeDealForm.addEventListener("change", updateCloseDealForm);
closeDealForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const outcome = closeDealForm.elements.outcome.value;
  const lossReason = outcome === "LOST" ? closeDealForm.elements.lossReason.value : null;
  const button = closeDealForm.querySelector("[type=submit]");
  closeDealError.hidden = true;
  button.disabled = true;
  try {
    const closed = await request(`/api/deals/${closingDeal.id}/close`, {
      method: "PATCH",
      body: JSON.stringify({ outcome, lossReason }),
    });
    closeDealDialog.close();
    await loadDeals();
    refreshPendingApprovals();
    announce(t("dealClosed")(closed.company, outcomeName(closed)));
  } catch (error) {
    closeDealError.textContent = error.message;
    closeDealError.hidden = false;
  } finally {
    button.disabled = false;
    if (closeDealDialog.open) restoreFocus(button, document.querySelector("#closeDealTitle"));
  }
});
document.querySelector("#closeCloseDealDialogButton").addEventListener("click", () => closeDealDialog.close());
document.querySelector("#cancelCloseDealButton").addEventListener("click", () => closeDealDialog.close());
