package com.example.b2bcrm.product;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

/** 수량이 minQuantity 이상일 때 전체 수량에 적용되는 단가. */
@Embeddable
public class PriceTier {

    @Column(nullable = false)
    private int minQuantity;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected PriceTier() {
    }

    public PriceTier(int minQuantity, BigDecimal unitPrice) {
        this.minQuantity = minQuantity;
        this.unitPrice = unitPrice;
    }

    public int getMinQuantity() {
        return minQuantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
