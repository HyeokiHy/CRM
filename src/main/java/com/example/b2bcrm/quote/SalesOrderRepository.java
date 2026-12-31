package com.example.b2bcrm.quote;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface SalesOrderRepository extends JpaRepository<SalesOrder, Long> {

    @Query("select o from SalesOrder o join fetch o.quote q join fetch q.deal order by o.id desc")
    List<SalesOrder> findAllWithDeal();

    boolean existsByQuoteDealId(Long dealId);
}
