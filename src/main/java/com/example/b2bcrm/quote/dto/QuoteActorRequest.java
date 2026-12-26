package com.example.b2bcrm.quote.dto;

import jakarta.validation.constraints.NotBlank;

/** 금액 승인이나 주문을 하는 사용자. */
public record QuoteActorRequest(@NotBlank String username, @NotBlank String password) {
}
