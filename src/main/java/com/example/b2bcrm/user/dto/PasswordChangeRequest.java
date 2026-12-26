package com.example.b2bcrm.user.dto;

import com.example.b2bcrm.user.PasswordHasher;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record PasswordChangeRequest(
    @NotBlank String currentPassword,
    @NotBlank @Size(min = PasswordHasher.MIN_LENGTH, max = PasswordHasher.MAX_LENGTH) String newPassword
) {
}
