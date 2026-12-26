package com.example.b2bcrm.user;

import java.util.List;
import java.util.Optional;
import com.example.b2bcrm.product.ProductFamily;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AppUserRepository extends JpaRepository<AppUser, Long> {

    Optional<AppUser> findByUsernameIgnoreCase(String username);

    List<AppUser> findAllByOrderByUsername();

    List<AppUser> findByTeam(ProductFamily team);

    boolean existsByJobLevel(JobLevel jobLevel);

    boolean existsByUsernameIgnoreCase(String username);
}
