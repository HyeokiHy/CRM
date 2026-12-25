package com.example.b2bcrm.notification;

import java.util.List;
import com.example.b2bcrm.quote.OrderPlacedEvent;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.event.TransactionalEventListener;

@Service
public class NotificationService {

    private final NotificationRepository notificationRepository;

    public NotificationService(NotificationRepository notificationRepository) {
        this.notificationRepository = notificationRepository;
    }

    /** 주문이 커밋된 뒤 별도 스레드에서 실행된다. 여기서 실패해도 주문은 유지된다. */
    @Async
    @TransactionalEventListener
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void notifyOrderPlaced(OrderPlacedEvent event) {
        notificationRepository.save(
            new Notification(event.dealOwner(), event.orderNumber(), event.company(), event.total()));
    }

    public List<NotificationResponse> findNotifications(String recipient) {
        return notificationRepository.findTop50ByRecipientIgnoreCaseOrderByIdDesc(recipient.trim()).stream()
            .map(NotificationResponse::from)
            .toList();
    }
}
