package com.example.b2bcrm.history;

/** 이력에 남은 Deal의 단계. 등록할 때의 시작 단계와 옮긴 뒤의 단계다. */
public record StageRecord(Long dealId, String action, String stage) {
}
