package com.example.b2bcrm.customer.dto;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

/** 고객사와 그 거래, 주문 이력. 볼 수 있는 Deal만 담는다. details는 없거나 볼 수 없으면 비어 있다. */
public record CustomerResponse(String name, Details details, BigDecimal orderTotal, List<DealHistory> deals) {

    public record Details(String address, String businessNumber, String contact) {
    }

    public record DealHistory(
        Long id, String owner, String stageCode, BigDecimal value, LocalDate closeDate, List<Order> orders
    ) {
    }

    public record Order(String orderNumber, BigDecimal total, LocalDateTime orderedAt) {
    }
}
