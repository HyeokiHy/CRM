// 현재 사용자의 주문 알림 화면. app.js와 quotes.js의 함수를 함께 쓴다.
const notificationTranslations = {
  en: {
    notifications: "Notifications",
    notificationsFor: (username) => `Notifications for ${username}`,
    noNotifications: "No notifications",
    orderPlaced: (company, order, total) => `${company} order ${order} was placed for ${total}.`,
  },
  ko: {
    notifications: "알림",
    notificationsFor: (username) => `${username} 알림`,
    noNotifications: "알림 없음",
    orderPlaced: (company, order, total) => `${company} 주문 ${order}이(가) ${total}에 접수되었습니다.`,
  },
  ja: {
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

async function openNotifications() {
  const username = currentUsername.value.trim();
  document.querySelector("#notificationDialogTitle").textContent = t("notificationsFor")(username);
  notificationList.replaceChildren();
  notificationDialog.showModal();
  try {
    const items = await request(`/api/notifications?${new URLSearchParams({ recipient: username })}`);
    notificationList.replaceChildren(...(items.length
      ? items.map((item) => make("p", "quote-card",
        t("orderPlaced")(item.company, item.orderNumber, formatCurrency(item.total))))
      : [make("div", "empty", t("noNotifications"))]));
  } catch (error) {
    notificationList.replaceChildren(make("p", "quote-error", error.message));
  }
}

document.querySelector("#notificationsButton").addEventListener("click", openNotifications);
document.querySelector("#closeNotificationDialogButton").addEventListener("click", () => notificationDialog.close());
