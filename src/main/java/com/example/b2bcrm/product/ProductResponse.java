package com.example.b2bcrm.product;

import java.math.BigDecimal;
import java.util.List;

public record ProductResponse(
    Long id,
    String sku,
    String name,
    ProductFamily family,
    boolean approvalRequired,
    List<Tier> priceTiers
) {
    public record Tier(int minQuantity, BigDecimal unitPrice) {
    }

    static ProductResponse from(Product product) {
        return new ProductResponse(
            product.getId(),
            product.getSku(),
            product.getName(),
            product.getFamily(),
            product.getFamily().requiresApproval(),
            product.getPriceTiers().stream()
                .map(tier -> new Tier(tier.getMinQuantity(), tier.getUnitPrice()))
                .toList()
        );
    }
}
