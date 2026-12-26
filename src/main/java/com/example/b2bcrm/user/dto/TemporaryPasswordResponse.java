package com.example.b2bcrm.user.dto;

/** 초기화한 임시 비밀번호. 해시만 저장하므로 이 응답에서 한 번만 볼 수 있다. */
public record TemporaryPasswordResponse(String temporaryPassword) {
}
