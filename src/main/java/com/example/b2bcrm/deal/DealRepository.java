package com.example.b2bcrm.deal;

import java.util.List;
import java.util.Optional;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DealRepository extends JpaRepository<Deal, Long> {

    List<Deal> findAllByOrderByIdDesc();

    /** 종료와 주문, 수정이 동시에 들어와도 하나씩 처리되도록 Deal을 잠근다. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    Optional<Deal> findWithLockById(Long id);

    /** 견적의 Deal을 잠근다. 견적보다 먼저 잠가야 기다린 뒤의 최신 값을 읽는다. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select d from Deal d where d.id = (select q.deal.id from Quote q where q.id = :quoteId)")
    Optional<Deal> findWithLockByQuoteId(@Param("quoteId") Long quoteId);
}
