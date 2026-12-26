package com.example.b2bcrm.user.dto;

import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.AppUserRole;
import com.example.b2bcrm.user.JobLevel;

public class UserResponse {

    private final Long id;
    private final String username;
    private final AppUserRole role;
    private final JobLevel jobLevel;
    private final ProductFamily team;
    private final boolean passwordChangeRequired;

    public UserResponse(
        Long id, String username, AppUserRole role, JobLevel jobLevel, ProductFamily team, boolean passwordChangeRequired
    ) {
        this.id = id;
        this.username = username;
        this.role = role;
        this.jobLevel = jobLevel;
        this.team = team;
        this.passwordChangeRequired = passwordChangeRequired;
    }

    public Long getId() {
        return id;
    }

    public String getUsername() {
        return username;
    }

    public AppUserRole getRole() {
        return role;
    }

    public JobLevel getJobLevel() {
        return jobLevel;
    }

    public ProductFamily getTeam() {
        return team;
    }

    public boolean isPasswordChangeRequired() {
        return passwordChangeRequired;
    }
}
