package com.example.b2bcrm.history;

import java.util.Collection;
import java.util.List;
import org.springframework.data.domain.Limit;
import org.springframework.data.repository.Repository;

/** 기록은 추가하고 읽기만 한다. 고치거나 지우는 메서드가 생기지 않도록 JpaRepository를 쓰지 않는다. */
public interface ChangeLogRepository extends Repository<ChangeLog, Long> {

    ChangeLog save(ChangeLog log);

    List<ChangeLog> findByIdLessThanOrderByIdDesc(Long before, Limit limit);

    List<ChangeLog> findByActionNotInAndIdLessThanOrderByIdDesc(Collection<String> actions, Long before, Limit limit);

    List<ChangeLog> findByDealIdInAndIdLessThanOrderByIdDesc(Collection<Long> dealIds, Long before, Limit limit);
}
