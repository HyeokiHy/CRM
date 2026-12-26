package com.example.b2bcrm.quote.dto;

import com.example.b2bcrm.product.ProductFamily;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

/** 제품군 승인. 테스트용 key가 있으면 팀 소속 대신 키를 확인한다. */
public record QuoteApproveRequest(
    @NotNull ProductFamily family,
    String key,
    @NotBlank String username,
    @NotBlank String password
) {
}
