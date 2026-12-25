package com.example.b2bcrm.quote.dto;

import com.example.b2bcrm.product.ProductFamily;

public record ApprovalKeyResponse(ProductFamily family, String approver, String key) {
}
