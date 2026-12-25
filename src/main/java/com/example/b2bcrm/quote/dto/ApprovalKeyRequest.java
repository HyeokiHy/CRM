package com.example.b2bcrm.quote.dto;

import com.example.b2bcrm.product.ProductFamily;
import jakarta.validation.constraints.NotNull;

public record ApprovalKeyRequest(@NotNull ProductFamily family) {
}
