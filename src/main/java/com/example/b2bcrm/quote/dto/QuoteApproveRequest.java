package com.example.b2bcrm.quote.dto;

import com.example.b2bcrm.product.ProductFamily;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record QuoteApproveRequest(@NotNull ProductFamily family, @NotBlank String key) {
}
