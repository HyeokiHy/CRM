package com.example.b2bcrm.deal;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface DealRepository extends JpaRepository<Deal, Long> {

    List<Deal> findAllByOrderByIdDesc();
}
