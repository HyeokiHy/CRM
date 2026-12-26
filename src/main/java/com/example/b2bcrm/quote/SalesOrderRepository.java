package com.example.b2bcrm.quote;

import java.util.List;
import com.example.b2bcrm.deal.Deal;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface SalesOrderRepository extends JpaRepository<SalesOrder, Long> {

    /** 이 회사 이름으로 주문까지 간 Deal. 대소문자는 구분하지 않는다. */
    @Query("select d from SalesOrder o join o.quote q join q.deal d where lower(d.company) = lower(:company)")
    List<Deal> findOrderedDeals(@Param("company") String company);
}
