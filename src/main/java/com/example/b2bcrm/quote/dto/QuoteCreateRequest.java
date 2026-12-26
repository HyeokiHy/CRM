package com.example.b2bcrm.quote.dto;

import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record QuoteCreateRequest(
    @NotNull Long dealId,
    @NotEmpty @Size(max = 20) List<@NotNull @Valid Line> lines,
    @NotBlank String username,
    @NotBlank String password
) {
    public record Line(@NotNull Long productId, @NotNull @Min(1) @Max(100_000) Integer quantity) {
    }
}
