package com.example.b2bcrm.user.mapper;

import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.AppUserRole;
import com.example.b2bcrm.user.JobLevel;
import com.example.b2bcrm.user.dto.UserCreateRequest;
import com.example.b2bcrm.user.dto.UserResponse;
import org.springframework.stereotype.Component;

@Component
public class UserMapper {

    /** 비밀번호는 해시로 바꿔야 하므로 여기서 옮기지 않는다. */
    public AppUser toEntity(UserCreateRequest request) {
        AppUser user = new AppUser();
        user.setUsername(request.getUsername().trim());
        user.setRole(AppUserRole.USER);
        user.assign(JobLevel.SALES, null);
        return user;
    }

    public UserResponse toResponse(AppUser user) {
        return new UserResponse(
            user.getId(), user.getUsername(), user.getRole(), user.getJobLevel(), user.getTeam(),
            user.isPasswordChangeRequired());
    }
}
