package com.example.b2bcrm.product;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 20)
    private String sku;

    @Column(nullable = false, length = 80)
    private String name;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 32)
    private ProductFamily family;

    @ElementCollection
    @CollectionTable(name = "product_price_tiers", joinColumns = @JoinColumn(name = "product_id"))
    @OrderBy("minQuantity")
    private List<PriceTier> priceTiers = new ArrayList<>();

    protected Product() {
    }

    public Product(String sku, String name, ProductFamily family, List<PriceTier> priceTiers) {
        this.sku = sku;
        this.name = name;
        this.family = family;
        this.priceTiers.addAll(priceTiers);
    }

    /** 수량이 속한 구간의 단가. 구간 단가는 초과분이 아니라 전체 수량에 적용된다. */
    public BigDecimal unitPriceFor(int quantity) {
        return priceTiers.stream()
            .filter(tier -> tier.getMinQuantity() <= quantity)
            .max(Comparator.comparingInt(PriceTier::getMinQuantity))
            .map(PriceTier::getUnitPrice)
            .orElseThrow(() -> new IllegalArgumentException("No price for " + sku + " at quantity " + quantity));
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public ProductFamily getFamily() {
        return family;
    }

    public List<PriceTier> getPriceTiers() {
        return priceTiers;
    }
}
