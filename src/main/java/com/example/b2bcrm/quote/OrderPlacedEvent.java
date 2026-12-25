package com.example.b2bcrm.quote;

import java.math.BigDecimal;

/** 주문이 만들어졌음을 알린다. 받는 쪽이 주문을 다시 조회하지 않아도 되도록 필요한 값을 담는다. */
public record OrderPlacedEvent(String orderNumber, String company, String dealOwner, BigDecimal total) {
}
