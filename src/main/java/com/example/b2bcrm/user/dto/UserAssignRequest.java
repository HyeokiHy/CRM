package com.example.b2bcrm.user.dto;

import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.JobLevel;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

/** 직급과 팀 지정. username과 password는 지정하는 관리자의 것이고, team이 없으면 팀에서 뺀다. */
public record UserAssignRequest(
    @NotNull JobLevel jobLevel,
    ProductFamily team,
    @NotBlank String username,
    @NotBlank String password
) {
}
