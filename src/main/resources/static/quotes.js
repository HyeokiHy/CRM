// 견적과 주문 화면. app.js의 translations, t, request, formatCurrency를 함께 쓴다.
const quoteTranslations = {
  en: {
    quotes: "Quotes",
    quotesFor: (company) => `Quotes for ${company}`,
    addProduct: "Add product",
    removeProduct: "Remove product",
    createQuote: "Create quote",
    product: "Product",
    quantity: "Quantity",
    noQuotes: "No quotes",
    quoteTitle: (id) => `Quote #${id}`,
    unitPriceAt: (price) => `${price} each`,
    tierFrom: (quantity, price) => `${quantity}+: ${price}`,
    teamApprovalRequired: (family) => `${family} products need approval from the ${family} team`,
    approvedBy: (family, approver) => `${family} products approved by ${approver}`,
    approveAsTeam: (family) => `Approve as ${family} team`,
    amountApprovalRequired: (level) => `This amount needs approval from ${level} or above`,
    amountApprovedBy: (approver) => `Amount approved by ${approver}`,
    approveAmount: "Approve amount",
    jobLevels: { PM: "a PM", TEAM_LEAD: "a team lead", C_LEVEL: "a C-level" },
    testApproval: (family) => `${family} product quote approval (test)`,
    approvalKey: (family) => `${family} approval key`,
    submitKey: "Approve with key",
    placeOrder: "Place order",
    quoteStatuses: { APPROVAL_REQUIRED: "Approval required", READY: "Ready to order", ORDERED: "Ordered" },
    families: { PACKAGING: "Packaging", SAFETY: "Safety", AUTOMATION: "Automation", ENERGY: "Energy" },
  },
  ko: {
    quotes: "견적",
    quotesFor: (company) => `${company} 견적`,
    addProduct: "제품 추가",
    removeProduct: "제품 제거",
    createQuote: "견적 작성",
    product: "제품",
    quantity: "수량",
    noQuotes: "견적 없음",
    quoteTitle: (id) => `견적 #${id}`,
    unitPriceAt: (price) => `개당 ${price}`,
    tierFrom: (quantity, price) => `${quantity}개 이상 ${price}`,
    teamApprovalRequired: (family) => `${family} 제품은 ${family} 팀의 승인이 필요합니다`,
    approvedBy: (family, approver) => `${family} 제품 승인 완료 (${approver})`,
    approveAsTeam: (family) => `${family} 팀으로 승인`,
    amountApprovalRequired: (level) => `이 금액은 ${level} 이상의 승인이 필요합니다`,
    amountApprovedBy: (approver) => `금액 승인 완료 (${approver})`,
    approveAmount: "금액 승인",
    jobLevels: { PM: "PM", TEAM_LEAD: "팀장", C_LEVEL: "C레벨" },
    testApproval: (family) => `${family} 제품 견적 승인(테스트)`,
    approvalKey: (family) => `${family} 승인 키`,
    submitKey: "키로 승인",
    placeOrder: "주문 전환",
    quoteStatuses: { APPROVAL_REQUIRED: "승인 필요", READY: "주문 가능", ORDERED: "주문 완료" },
    families: { PACKAGING: "포장", SAFETY: "안전", AUTOMATION: "자동화", ENERGY: "에너지" },
  },
  ja: {
    quotes: "見積",
    quotesFor: (company) => `${company} の見積`,
    addProduct: "製品を追加",
    removeProduct: "製品を削除",
    createQuote: "見積を作成",
    product: "製品",
    quantity: "数量",
    noQuotes: "見積なし",
    quoteTitle: (id) => `見積 #${id}`,
    unitPriceAt: (price) => `単価 ${price}`,
    tierFrom: (quantity, price) => `${quantity}個以上 ${price}`,
    teamApprovalRequired: (family) => `${family}製品は${family}チームの承認が必要です`,
    approvedBy: (family, approver) => `${family}製品は承認済みです (${approver})`,
    approveAsTeam: (family) => `${family}チームとして承認`,
    amountApprovalRequired: (level) => `この金額は${level}以上の承認が必要です`,
    amountApprovedBy: (approver) => `金額は承認済みです (${approver})`,
    approveAmount: "金額を承認",
    jobLevels: { PM: "PM", TEAM_LEAD: "チーム長", C_LEVEL: "経営層" },
    testApproval: (family) => `${family}製品の見積承認（テスト）`,
    approvalKey: (family) => `${family}の承認キー`,
    submitKey: "キーで承認",
    placeOrder: "注文に変換",
    quoteStatuses: { APPROVAL_REQUIRED: "承認が必要", READY: "注文可能", ORDERED: "注文済み" },
    families: { PACKAGING: "包装", SAFETY: "安全", AUTOMATION: "自動化", ENERGY: "エネルギー" },
  },
};
Object.entries(quoteTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const quoteDialog = document.querySelector("#quoteDialog");
const quoteForm = document.querySelector("#quoteForm");
const quoteLines = document.querySelector("#quoteLines");
const quoteList = document.querySelector("#quoteList");
const quoteError = document.querySelector("#quoteError");
let products = [];
let quoteDeal = null;

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

// 처리 중에는 버튼을 막고, 실패하면 견적 창 안에 이유를 보여준다.
async function runQuoteAction(button, action) {
  quoteError.hidden = true;
  if (button) button.disabled = true;
  try {
    await action();
  } catch (error) {
    quoteError.textContent = error.message;
    quoteError.hidden = false;
  } finally {
    if (button) button.disabled = false;
    restoreFocus(button, document.querySelector("#quoteDialogTitle"));
  }
}

function openQuotes(deal) {
  quoteDeal = deal;
  document.querySelector("#quoteDialogTitle").textContent = t("quotesFor")(companyName(deal));
  quoteForm.hidden = !deal.company;
  quoteLines.replaceChildren();
  quoteList.replaceChildren();
  updateQuotePreview();
  quoteDialog.showModal();
  runQuoteAction(null, async () => {
    products = await request("/api/products");
    addQuoteLine();
    await loadQuotes();
  });
}

function addQuoteLine() {
  const line = document.querySelector("#quoteLineTemplate").content.cloneNode(true).firstElementChild;
  const select = line.querySelector(".quote-product");
  products.forEach((product) => {
    select.append(new Option(`${product.name} (${t(`families.${product.family}`)})`, product.id));
  });
  line.querySelector("button").addEventListener("click", () => {
    line.remove();
    updateQuotePreview();
  });
  line.addEventListener("input", updateQuotePreview);
  quoteLines.append(line);
  applyLanguage();
  updateQuotePreview();
}

function readQuoteLines() {
  return [...quoteLines.children].map((line) => ({
    line,
    product: products.find((product) => product.id === Number(line.querySelector(".quote-product").value)),
    quantity: Number(line.querySelector(".quote-quantity").value),
  }));
}

// 미리보기일 뿐이고, 실제 가격은 서버가 다시 계산한다.
function updateQuotePreview() {
  const lines = readQuoteLines();
  const totals = new Map();
  lines.forEach(({ product, quantity }) => totals.set(product, (totals.get(product) || 0) + quantity));

  let total = 0;
  lines.forEach(({ line, product, quantity }) => {
    const tier = product.priceTiers.findLast((item) => item.minQuantity <= totals.get(product));
    const tiers = product.priceTiers
      .map((item) => t("tierFrom")(item.minQuantity, formatCurrency(item.unitPrice)))
      .join(" · ");
    total += tier ? tier.unitPrice * quantity : 0;
    line.querySelector(".quote-price").textContent = tier
      ? `${t("unitPriceAt")(formatCurrency(tier.unitPrice))} (${tiers})`
      : tiers;
  });
  document.querySelector("#quotePreviewTotal").textContent = formatCurrency(total);
}

async function createQuote() {
  await request("/api/quotes", {
    method: "POST",
    body: JSON.stringify({
      dealId: quoteDeal.id,
      lines: readQuoteLines().map(({ product, quantity }) => ({ productId: product.id, quantity })),
    }),
  });
  quoteLines.replaceChildren();
  addQuoteLine();
  await loadQuotes();
}

async function loadQuotes() {
  const deal = quoteDeal;
  const quotes = await request(`/api/quotes?dealId=${deal.id}`);
  refreshPendingApprovals();
  if (deal !== quoteDeal) return;
  quoteList.replaceChildren(
    ...(quotes.length ? quotes.map(renderQuote) : [make("div", "empty", t("noQuotes"))]),
  );
}

function renderQuote(quote) {
  const card = make("article", "quote-card");
  card.setAttribute("aria-label", t("quoteTitle")(quote.id));

  const head = make("div", "quote-row");
  head.append(
    make("h3", "", t("quoteTitle")(quote.id)),
    make("span", `quote-status ${quote.status}`, t(`quoteStatuses.${quote.status}`)),
    make("strong", "", quote.masked ? t("hiddenValue") : formatCurrency(quote.total)),
  );
  card.append(head);
  if (quote.masked) return card;

  quote.lines.forEach((line) => {
    card.append(make("p", "deal-meta",
      `${line.productName}: ${line.quantity} × ${formatCurrency(line.unitPrice)} = ${formatCurrency(line.lineTotal)}`));
  });
  if (quote.amountApproval) card.append(renderAmountApproval(quote));
  quote.approvals.forEach((approval) => card.append(renderApproval(quote, approval)));

  if (quote.status === "ORDERED") {
    card.append(make("p", "quote-order", quote.orderNumber));
  } else {
    const order = make("button", "primary", t("placeOrder"));
    order.type = "button";
    order.disabled = quote.status !== "READY";
    order.addEventListener("click", () => runQuoteAction(order, async () => {
      await postQuote(quote, "order");
    }));
    card.append(order);
  }
  return card;
}

async function postQuote(quote, action, body = {}) {
  await request(`/api/quotes/${quote.id}/${action}`, {
    method: "POST",
    body: JSON.stringify(body),
  });
  await loadQuotes();
}

function renderAmountApproval(quote) {
  const { requiredLevel, approvedBy } = quote.amountApproval;
  if (approvedBy) return make("p", "quote-approval done", t("amountApprovedBy")(approvedBy));

  const box = make("div", "quote-approval");
  const approve = make("button", "primary", t("approveAmount"));
  approve.type = "button";
  approve.addEventListener("click", () => runQuoteAction(approve, () => postQuote(quote, "amount-approval")));
  box.append(make("p", "", t("amountApprovalRequired")(t(`jobLevels.${requiredLevel}`))), approve);
  return box;
}

function renderApproval(quote, approval) {
  const family = t(`families.${approval.family}`);
  if (approval.approvedBy) {
    return make("p", "quote-approval done", t("approvedBy")(family, approval.approvedBy));
  }

  const box = make("form", "quote-approval");
  const keyInput = make("input");
  keyInput.required = true;
  keyInput.autocomplete = "off";
  keyInput.setAttribute("aria-label", t("approvalKey")(family));
  keyInput.placeholder = t("approvalKey")(family);

  const approve = make("button", "primary", t("approveAsTeam")(family));
  approve.type = "button";
  approve.addEventListener("click", () => runQuoteAction(approve, () =>
    postQuote(quote, "approvals", { family: approval.family })));

  const issue = make("button", "ghost", t("testApproval")(family));
  issue.type = "button";
  issue.addEventListener("click", () => runQuoteAction(issue, async () => {
    const issued = await request(`/api/quotes/${quote.id}/test-approval-key`, {
      method: "POST",
      body: JSON.stringify({ family: approval.family }),
    });
    keyInput.value = issued.key;
  }));

  const submit = make("button", "ghost", t("submitKey"));
  submit.type = "submit";
  box.addEventListener("submit", (event) => {
    event.preventDefault();
    runQuoteAction(submit, () => postQuote(quote, "approvals", { family: approval.family, key: keyInput.value }));
  });

  const row = make("div", "quote-row");
  row.append(keyInput, submit);
  box.append(make("p", "", t("teamApprovalRequired")(family)), approve, issue, row);
  return box;
}

document.querySelector("#closeQuoteDialogButton").addEventListener("click", () => quoteDialog.close());
document.querySelector("#addQuoteLineButton").addEventListener("click", addQuoteLine);
quoteForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runQuoteAction(event.submitter, createQuote);
});
