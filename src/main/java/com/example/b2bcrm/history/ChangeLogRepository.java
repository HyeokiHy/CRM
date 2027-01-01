package com.example.b2bcrm.history;

import java.util.Collection;
import java.util.List;
import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;

/** 기록은 추가하고 읽기만 한다. 고치거나 지우는 메서드가 생기지 않도록 JpaRepository를 쓰지 않는다. */
public interface ChangeLogRepository extends Repository<ChangeLog, Long> {

    ChangeLog save(ChangeLog log);

    List<ChangeLog> findByIdLessThanOrderByIdDesc(Long before, Limit limit);

    List<ChangeLog> findByActionNotInAndIdLessThanOrderByIdDesc(Collection<String> actions, Long before, Limit limit);

    /** 모든 Deal이 거친 단계. 실주로 종료한 것은 다음 단계로 간 것이 아니라서 뺀다. 같은 단계로 여러 번 옮겨도 하나만 돌려준다. */
    @Query("""
        select distinct new com.example.b2bcrm.history.StageRecord(l.dealId, l.action, c.after)
        from ChangeLog l join l.changes c
        where l.action in ('DEAL_CREATED', 'DEAL_MOVED', 'DEAL_WON') and c.field = 'stage'
        """)
    List<StageRecord> findStageRecords();

    List<ChangeLog> findByDealIdInAndIdLessThanOrderByIdDesc(Collection<Long> dealIds, Long before, Limit limit);
}
