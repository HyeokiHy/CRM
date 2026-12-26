package com.example.b2bcrm.user.dto;

import jakarta.validation.constraints.NotBlank;

/** 사용자 목록을 보는 관리자. */
public record UserListRequest(@NotBlank String username, @NotBlank String password) {
}
