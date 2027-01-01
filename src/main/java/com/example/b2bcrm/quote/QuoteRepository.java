package com.example.b2bcrm.quote;

import java.util.List;
import java.util.Optional;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.JobLevel;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface QuoteRepository extends JpaRepository<Quote, Long> {

    List<Quote> findByDealIdOrderByIdDesc(Long dealId);

    /** 주문 전 견적 중 이 팀이나 직급의 승인을 기다리는 것. 실주한 Deal은 주문할 수 없으므로 뺀다. */
    @Query("""
        select q from Quote q join fetch q.deal d left join fetch q.order
        where (d.outcome is null or d.outcome <> com.example.b2bcrm.deal.DealOutcome.LOST)
          and not exists (select o from SalesOrder o where o.quote = q)
          and (exists (select a from q.approvals a where a.family = :team and a.approvedAt is null)
            or (q.requiredLevel in :levels and q.amountApprovedBy is null))
        order by q.id desc
        """)
    List<Quote> findWaitingFor(@Param("team") ProductFamily team, @Param("levels") List<JobLevel> levels);

    /** 주문 전 견적 중 누구의 승인이든 기다리는 것. 실주한 Deal은 뺀다. */
    @Query("""
        select q from Quote q join fetch q.deal d left join fetch q.order
        where (d.outcome is null or d.outcome <> com.example.b2bcrm.deal.DealOutcome.LOST)
          and not exists (select o from SalesOrder o where o.quote = q)
          and (exists (select a from q.approvals a where a.approvedAt is null)
            or (q.requiredLevel is not null and q.amountApprovedBy is null))
        """)
    List<Quote> findWaiting();

    boolean existsByDealId(Long dealId);

    /** 승인과 주문이 동시에 들어와도 하나씩 처리되도록 견적을 잠근다. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    Optional<Quote> findWithLockById(Long id);
}
