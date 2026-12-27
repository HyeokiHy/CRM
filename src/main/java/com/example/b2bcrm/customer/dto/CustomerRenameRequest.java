package com.example.b2bcrm.customer.dto;

import com.example.b2bcrm.deal.Deal;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/** newName이 이미 있는 고객사면 그 고객사로 합쳐진다. */
public record CustomerRenameRequest(
    @NotBlank String name,
    @NotBlank @Size(max = Deal.MAX_COMPANY_LENGTH) String newName
) {
}
