package com.example.b2bcrm.attachment;

import jakarta.validation.constraints.NotBlank;

/** 첨부 파일을 받거나 지우는 사용자. */
public record AttachmentActorRequest(@NotBlank String username, @NotBlank String password) {
}
