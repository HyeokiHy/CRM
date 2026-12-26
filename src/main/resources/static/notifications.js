// 현재 사용자의 주문 알림 화면. app.js와 quotes.js의 함수를 함께 쓴다.
const notificationTranslations = {
  en: {
    approvalNeeded: (company, quote, total) => `${company} quote #${quote} (${total}) needs your approval`,
    approvalFamily: (family) => `${family} products`,
    approvalAmount: "Amount",
    notifications: "Notifications",
    notificationsFor: (username) => `Notifications for ${username}`,
    noNotifications: "No notifications",
    orderPlaced: (company, order, total) => `${company} order ${order} was placed for ${total}.`,
  },
  ko: {
    approvalNeeded: (company, quote, total) => `${company} 견적 #${quote} (${total})에 승인이 필요합니다`,
    approvalFamily: (family) => `${family} 제품`,
    approvalAmount: "금액",
    notifications: "알림",
    notificationsFor: (username) => `${username} 알림`,
    noNotifications: "알림 없음",
    orderPlaced: (company, order, total) => `${company} 주문 ${order}이(가) ${total}에 접수되었습니다.`,
  },
  ja: {
    approvalNeeded: (company, quote, total) => `${company} の見積 #${quote} (${total}) に承認が必要です`,
    approvalFamily: (family) => `${family}製品`,
    approvalAmount: "金額",
    notifications: "通知",
    notificationsFor: (username) => `${username} の通知`,
    noNotifications: "通知なし",
    orderPlaced: (company, order, total) => `${company} の注文 ${order} を ${total} で受け付けました。`,
  },
};
Object.entries(notificationTranslations).forEach(([language, texts]) => Object.assign(translations[language], texts));
applyLanguage();

const notificationDialog = document.querySelector("#notificationDialog");
const notificationList = document.querySelector("#notificationList");

function loadPendingApprovals(username) {
  return request(`/api/quotes/pending-approvals?${new URLSearchParams({ approver: username })}`);
}

function showPendingCount(count) {
  const badge = document.querySelector("#pendingApprovalCount");
  badge.textContent = count;
  badge.hidden = count === 0;
}

// 버튼의 숫자는 보조 정보라, 불러오지 못해도 하던 일을 막지 않는다.
async function refreshPendingApprovals() {
  const username = currentUsername.value.trim();
  try {
    const pending = username ? await loadPendingApprovals(username) : [];
    if (username === currentUsername.value.trim()) showPendingCount(pending.length);
  } catch (error) {
    console.error(error);
  }
}

// 누르면 그 견적이 있는 견적 창을 연다.
function renderPendingApproval(item) {
  const kinds = [
    item.family && t("approvalFamily")(t(`families.${item.family}`)),
    item.requiredLevel && t("approvalAmount"),
  ].filter(Boolean).join(", ");
  const button = make("button", "quote-card pending-approval",
    `${t("approvalNeeded")(item.company, item.quoteId, formatCurrency(item.total))} (${kinds})`);
  button.type = "button";
  button.addEventListener("click", () => {
    notificationDialog.close();
    openQuotes({ id: item.dealId, company: item.company });
  });
  return button;
}

async function openNotifications() {
  const username = currentUsername.value.trim();
  document.querySelector("#notificationDialogTitle").textContent = t("notificationsFor")(username);
  notificationList.replaceChildren();
  notificationDialog.showModal();
  try {
    const [pending, items] = await Promise.all([
      loadPendingApprovals(username),
      request(`/api/notifications?${new URLSearchParams({ recipient: username })}`),
    ]);
    showPendingCount(pending.length);
    const cards = [...pending.map(renderPendingApproval), ...items.map((item) => make("p", "quote-card",
      t("orderPlaced")(item.company, item.orderNumber, formatCurrency(item.total))))];
    notificationList.replaceChildren(...(cards.length ? cards : [make("div", "empty", t("noNotifications"))]));
  } catch (error) {
    notificationList.replaceChildren(make("p", "quote-error", error.message));
  }
}

document.querySelector("#notificationsButton").addEventListener("click", openNotifications);
document.querySelector("#closeNotificationDialogButton").addEventListener("click", () => notificationDialog.close());
currentUsername.addEventListener("change", refreshPendingApprovals);
refreshPendingApprovals();
