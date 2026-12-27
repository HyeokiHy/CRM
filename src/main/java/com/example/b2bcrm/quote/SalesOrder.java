package com.example.b2bcrm.quote;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

/** 견적에서 전환된 주문. 견적 하나에 주문은 하나뿐이다. */
@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "quote_id", nullable = false, unique = true, updatable = false)
    private Quote quote;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal total;

    @Column(nullable = false, updatable = false)
    private LocalDateTime orderedAt = LocalDateTime.now();

    protected SalesOrder() {
    }

    public SalesOrder(Quote quote) {
        this.quote = quote;
        this.total = quote.getTotal();
        quote.ordered(this);
    }

    public Quote getQuote() {
        return quote;
    }

    public String getOrderNumber() {
        return String.format("ORD-%05d", id);
    }

    public BigDecimal getTotal() {
        return total;
    }

    public LocalDateTime getOrderedAt() {
        return orderedAt;
    }
}
