package com.example.b2bcrm.user;

import java.time.LocalDateTime;
import com.example.b2bcrm.product.ProductFamily;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_users")
public class AppUser {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 60)
    private String username;

    @Column(nullable = false, length = 120)
    private String password;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 16)
    private AppUserRole role;

    /** 이 항목이 생기기 전에 만든 사용자는 값이 없다. */
    @Enumerated(EnumType.STRING)
    @Column(length = 16)
    private JobLevel jobLevel;

    /** 소속 팀이 맡은 제품군. 제품군을 맡지 않으면 없다. */
    @Enumerated(EnumType.STRING)
    @Column(length = 32)
    private ProductFamily team;

    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @PrePersist
    void onCreate() {
        createdAt = LocalDateTime.now();
    }

    public Long getId() {
        return id;
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }

    public AppUserRole getRole() {
        return role;
    }

    public void setRole(AppUserRole role) {
        this.role = role;
    }

    public JobLevel getJobLevel() {
        return jobLevel == null ? JobLevel.SALES : jobLevel;
    }

    public ProductFamily getTeam() {
        return team;
    }

    public void assign(JobLevel jobLevel, ProductFamily team) {
        this.jobLevel = jobLevel;
        this.team = team;
    }

    public boolean hasAssignment() {
        return jobLevel != null;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
