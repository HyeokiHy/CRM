package com.example.b2bcrm.quote;

import java.util.List;
import java.util.Optional;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;

public interface QuoteRepository extends JpaRepository<Quote, Long> {

    List<Quote> findByDealIdOrderByIdDesc(Long dealId);

    boolean existsByDealId(Long dealId);

    /** 승인과 주문이 동시에 들어와도 하나씩 처리되도록 견적을 잠근다. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    Optional<Quote> findWithLockById(Long id);
}
