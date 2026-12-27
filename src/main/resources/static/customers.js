// 고객사 정보와 거래·주문 이력, 새 거래에서 고객사를 고르는 칸. app.js와 quotes.js의 함수를 함께 쓴다.
const customerTranslations = {
  en: {
    address: "Address",
    businessNumber: "Business number",
    mainContact: "Main contact",
    saveDetails: "Save details",
    detailsSaved: "Details saved",
    noDetails: "No customer details to show. A PM or above can add them.",
    customers: "Customers",
    chooseCustomer: "Choose a customer",
    newCustomer: "+ New customer",
    newCustomerName: "New customer name",
    similarCustomers: (names) => `Already in the list: ${names}. Choose it above if it is the same company.`,
    noCustomers: "No customers yet",
    customerSummary: (deals, orders, total) => `Deals ${deals} · Orders ${orders} · Ordered ${total}`,
    orderLine: (order, total, date) => `${order} · ${total} · ${date}`,
    customerName: "Customer name",
    renameCustomer: "Rename",
    confirmMerge: (name, target) => `${target} already exists. Merge all deals of ${name} into it? This cannot be undone.`,
  },
  ko: {
    address: "주소",
    businessNumber: "사업자번호",
    mainContact: "대표 연락처",
    saveDetails: "정보 저장",
    detailsSaved: "저장했습니다",
    noDetails: "표시할 고객사 정보가 없습니다. PM 이상이 입력할 수 있습니다.",
    customers: "고객사",
    chooseCustomer: "고객사를 고르세요",
    newCustomer: "+ 새 고객사",
    newCustomerName: "새 고객사 이름",
    similarCustomers: (names) => `이미 있는 고객사: ${names}. 같은 회사라면 위에서 골라 주세요.`,
    noCustomers: "아직 고객사가 없습니다",
    customerSummary: (deals, orders, total) => `거래 ${deals}건 · 주문 ${orders}건 · 주문 금액 ${total}`,
    orderLine: (order, total, date) => `${order} · ${total} · ${date}`,
    customerName: "고객사 이름",
    renameCustomer: "이름 변경",
    confirmMerge: (name, target) => `${target}이(가) 이미 있습니다. ${name}의 거래를 모두 합칠까요? 되돌릴 수 없습니다.`,
  },
  ja: {
    address: "住所",
    businessNumber: "事業者番号",
    mainContact: "代表連絡先",
    saveDetails: "情報を保存",
    detailsSaved: "保存しました",
    noDetails: "表示できる顧客情報がありません。PM以上が入力できます。",
    customers: "顧客",
    chooseCustomer: "顧客を選択",
    newCustomer: "+ 新しい顧客",
    newCustomerName: "新しい顧客名",
    similarCustomers: (names) => `登録済みの顧客: ${names}。同じ会社なら上から選択してください。`,
    noCustomers: "顧客はまだありません",
    customerSummary: (deals, orders, total) => `商談 ${deals}件 · 注文 ${orders}件 · 注文金額 ${total}`,
    orderLine: (order, total, date) => `${order} · ${total} · ${date}`,
    customerName: "顧客名",
    renameCustomer: "名前を変更",
    confirmMerge: (name, target) => `${target} は既にあります。${name} の商談をすべて統合しますか？元に戻せません。`,
  },
};
Object.entries(customerTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const customerDialog = document.querySelector("#customerDialog");
const customerList = document.querySelector("#customerList");
const customerError = document.querySelector("#customerError");
const customerSelect = document.querySelector("#customerSelect");
const companyInput = document.querySelector("#company");
const similarHint = document.querySelector("#similarCustomers");
let customerNames = [];

function sameName(left, right) {
  return left.trim().toLowerCase() === right.trim().toLowerCase();
}

// 새 고객사를 고르면 이름을 입력하는 칸이 나타난다. 저장할 때는 언제나 #company의 값을 쓴다.
async function setupCustomerSelect(company) {
  customerNames = (await request("/api/customers")).map((customer) => customer.name);
  const choose = new Option(t("chooseCustomer"), "");
  choose.disabled = true;
  const create = new Option(t("newCustomer"), "new");
  create.dataset.new = "true";
  customerSelect.replaceChildren(choose, create, ...customerNames.map((name) => new Option(name)));
  const known = [...customerSelect.options].findIndex((option) => !option.dataset.new && option.value && sameName(option.value, company));
  customerSelect.selectedIndex = Math.max(known, 0);
  companyInput.value = company;
  showCompanyInput(false);
}

function showCompanyInput(visible) {
  companyInput.closest("label").hidden = !visible;
  companyInput.required = visible;
  similarHint.hidden = true;
}

customerSelect.addEventListener("change", () => {
  const isNew = Boolean(customerSelect.selectedOptions[0].dataset.new);
  companyInput.value = isNew ? "" : customerSelect.value;
  showCompanyInput(isNew);
  if (isNew) companyInput.focus();
});

// "Atlas"와 "Atlas Components"처럼 한쪽이 다른 쪽을 포함하면 같은 회사일 수 있다고 알려준다.
companyInput.addEventListener("input", () => {
  const typed = companyInput.value.trim().toLowerCase();
  const similar = typed.length < 2 ? [] : customerNames.filter((name) => {
    const known = name.toLowerCase();
    return known.includes(typed) || typed.includes(known);
  });
  similarHint.textContent = t("similarCustomers")(similar.slice(0, 3).join(", "));
  similarHint.hidden = similar.length === 0;
});

async function loadCustomers() {
  const customers = await request("/api/customers");
  customerNames = customers.map((customer) => customer.name);
  customerList.replaceChildren(
    ...(customers.length ? customers.map(renderCustomer) : [make("div", "empty", t("noCustomers"))]),
  );
}

async function runCustomerAction(action) {
  customerError.hidden = true;
  try {
    await action();
  } catch (error) {
    customerError.textContent = error.message;
    customerError.hidden = false;
  } finally {
    restoreFocus(null, document.querySelector("#customerDialogTitle"));
  }
}

function renderCustomer(customer) {
  const card = make("details", "quote-card customer-card");
  const orderCount = customer.deals.reduce((sum, deal) => sum + deal.orders.length, 0);
  const summary = make("summary");
  summary.append(make("strong", "", customer.name),
    make("span", "deal-meta", t("customerSummary")(customer.deals.length, orderCount, formatCurrency(customer.orderTotal))));
  card.append(summary);

  if (currentUser.role === "ADMIN" || currentUser.jobLevel !== "SALES") {
    card.append(renderRename(customer), renderDetailsForm(customer));
  } else {
    card.append(renderDetails(customer.details));
  }
  customer.deals.forEach((deal) => {
    const row = make("div", "customer-deal");
    row.append(make("p", "", [
      t(`stages.${deal.stageCode}.name`), deal.owner, formatCurrency(deal.value),
      formatDate(new Date(`${deal.closeDate}T00:00:00`)),
    ].join(" · ")));
    deal.orders.forEach((order) => row.append(make("p", "quote-order",
      t("orderLine")(order.orderNumber, formatCurrency(order.total), formatDate(new Date(order.orderedAt))))));
    card.append(row);
  });
  return card;
}

const detailFields = [["address", "address", 200], ["businessNumber", "businessNumber", 12], ["contact", "mainContact", 80]];

function renderDetails(details) {
  const lines = detailFields.filter(([field]) => details?.[field])
    .map(([field, label]) => make("p", "", `${t(label)}: ${details[field]}`));
  const box = make("div", "customer-details");
  box.append(...(lines.length ? lines : [make("p", "deal-meta", t("noDetails"))]));
  return box;
}

function renderDetailsForm(customer) {
  const form = make("form", "customer-details form-grid");
  detailFields.forEach(([field, label, maxLength]) => {
    const input = make("input");
    input.name = field;
    input.maxLength = maxLength;
    input.value = customer.details?.[field] || "";
    if (field === "businessNumber") {
      input.pattern = "\\d{3}-?\\d{2}-?\\d{5}";
      input.placeholder = "123-45-67890";
      input.title = "123-45-67890";
    }
    const wrapper = make("label");
    wrapper.append(make("span", "", t(label)), input);
    form.append(wrapper);
  });
  const button = make("button", "ghost", t("saveDetails"));
  const result = make("p", "user-result");
  result.setAttribute("role", "status");
  form.append(button, result);
  form.addEventListener("input", () => { result.textContent = ""; });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runCustomerAction(async () => {
      await request("/api/customers/details", {
        method: "PUT",
        body: JSON.stringify({ name: customer.name, ...Object.fromEntries(new FormData(form)) }),
      });
      result.textContent = t("detailsSaved");
    });
  });
  return form;
}

function renderRename(customer) {
  const form = make("form", "quote-row");
  const input = make("input");
  input.required = true;
  input.maxLength = 80;
  input.value = customer.name;
  input.setAttribute("aria-label", t("customerName"));
  const button = make("button", "ghost", t("renameCustomer"));
  form.append(input, button);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const target = customerNames.find((name) => sameName(name, input.value) && !sameName(name, customer.name));
    if (target && !confirm(t("confirmMerge")(customer.name, target))) return;
    runCustomerAction(async () => {
      await request("/api/customers", {
        method: "PATCH",
        body: JSON.stringify({ name: customer.name, newName: input.value }),
      });
      await Promise.all([loadCustomers(), loadDeals()]);
    });
  });
  return form;
}

document.querySelector("#customersButton").addEventListener("click", () => {
  customerList.replaceChildren();
  customerDialog.showModal();
  runCustomerAction(loadCustomers);
});
document.querySelector("#closeCustomerDialogButton").addEventListener("click", () => customerDialog.close());
