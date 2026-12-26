package com.example.b2bcrm.product;

import java.math.BigDecimal;
import java.util.List;
import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.stereotype.Component;

/** 예시 제품. 이미 있는 SKU는 건드리지 않는다. */
@Component
public class ProductSeedData implements SmartInitializingSingleton {

    private final ProductRepository productRepository;

    public ProductSeedData(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Override
    public void afterSingletonsInstantiated() {
        register("PKG-100", "Packaging Film Roll", ProductFamily.PACKAGING,
            tier(1, "120"), tier(50, "110"), tier(200, "95"));
        register("SAF-100", "Safety Sensor Kit", ProductFamily.SAFETY,
            tier(1, "350"), tier(20, "320"), tier(100, "280"));
        register("AUT-200", "Conveyor Controller", ProductFamily.AUTOMATION,
            tier(1, "4200"), tier(5, "3950"), tier(20, "3600"));
        register("ENE-300", "Solar Inverter 10kW", ProductFamily.ENERGY,
            tier(1, "8900"), tier(10, "8400"), tier(50, "7700"));
    }

    private void register(String sku, String name, ProductFamily family, PriceTier... tiers) {
        if (!productRepository.existsBySku(sku)) {
            productRepository.save(new Product(sku, name, family, List.of(tiers)));
        }
    }

    private static PriceTier tier(int minQuantity, String unitPrice) {
        return new PriceTier(minQuantity, new BigDecimal(unitPrice));
    }
}
