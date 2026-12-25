package com.example.b2bcrm.notification;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record NotificationResponse(
    Long id,
    String recipient,
    String orderNumber,
    String company,
    BigDecimal total,
    LocalDateTime createdAt
) {
    static NotificationResponse from(Notification notification) {
        return new NotificationResponse(
            notification.getId(),
            notification.getRecipient(),
            notification.getOrderNumber(),
            notification.getCompany(),
            notification.getTotal(),
            notification.getCreatedAt()
        );
    }
}
