package com.example.b2bcrm.notification;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface NotificationRepository extends JpaRepository<Notification, Long> {

    List<Notification> findTop50ByRecipientIgnoreCaseOrderByIdDesc(String recipient);
}
