package com.example.b2bcrm.history;

import java.time.Instant;
import java.util.List;

/** 최신순 이력. hasMore면 마지막 항목의 id를 before로 보내 이어서 읽는다. */
public record HistoryResponse(List<Item> items, boolean hasMore) {

    public record Item(
        Long id, Instant occurredAt, String actor, String action, Long dealId, String subject,
        List<FieldChange> changes
    ) {

        static Item from(ChangeLog log) {
            return new Item(
                log.getId(), log.getOccurredAt(), log.getActor(), log.getAction(), log.getDealId(), log.getSubject(),
                List.copyOf(log.getChanges()));
        }
    }
}
