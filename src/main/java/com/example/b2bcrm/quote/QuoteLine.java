package com.example.b2bcrm.quote;

import java.math.BigDecimal;
import com.example.b2bcrm.product.Product;
import com.example.b2bcrm.product.ProductFamily;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/** 견적 품목. 나중에 제품 가격이 바뀌어도 견적은 그대로이도록 작성 시점의 값을 저장한다. */
@Entity
@Table(name = "quote_lines")
public class QuoteLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 20)
    private String sku;

    @Column(nullable = false, length = 80)
    private String productName;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 32)
    private ProductFamily family;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected QuoteLine() {
    }

    public QuoteLine(Product product, int quantity) {
        this.sku = product.getSku();
        this.productName = product.getName();
        this.family = product.getFamily();
        this.quantity = quantity;
        this.unitPrice = product.unitPriceFor(quantity);
    }

    public BigDecimal getLineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }

    public String getSku() {
        return sku;
    }

    public String getProductName() {
        return productName;
    }

    public ProductFamily getFamily() {
        return family;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
