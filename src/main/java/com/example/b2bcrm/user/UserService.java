package com.example.b2bcrm.user;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.dto.UserAssignRequest;
import com.example.b2bcrm.user.dto.UserCreateRequest;
import com.example.b2bcrm.user.dto.UserListRequest;
import com.example.b2bcrm.user.dto.UserResponse;
import com.example.b2bcrm.user.mapper.UserMapper;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class UserService {

    private final AppUserRepository userRepository;
    private final UserMapper userMapper;

    public UserService(AppUserRepository userRepository, UserMapper userMapper) {
        this.userRepository = userRepository;
        this.userMapper = userMapper;
    }

    public UserResponse createUser(UserCreateRequest request) {
        String username = request.getUsername().trim();
        if (userRepository.existsByUsernameIgnoreCase(username)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Username already exists.");
        }

        AppUser user = userMapper.toEntity(request);
        return userMapper.toResponse(userRepository.save(user));
    }

    public List<UserResponse> findUsers(UserListRequest request) {
        requireUserAdmin(authenticate(request.username(), request.password()));
        return userRepository.findAllByOrderByUsername().stream().map(userMapper::toResponse).toList();
    }

    public UserResponse assignUser(Long id, UserAssignRequest request) {
        requireUserAdmin(authenticate(request.username(), request.password()));
        AppUser user = userRepository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found."));
        user.assign(request.jobLevel(), request.team());
        return userMapper.toResponse(userRepository.save(user));
    }

    private void requireUserAdmin(AppUser actor) {
        if (!isAdmin(actor)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Only an admin can manage users.");
        }
    }

    public Optional<AppUser> findByUsername(String username) {
        return userRepository.findByUsernameIgnoreCase(username.trim());
    }

    /** 이 사용자가 맡는 금액 승인 직급. 바로 아래 직급에 아무도 없으면 그 직급의 승인도 맡는다. */
    public List<JobLevel> approvalLevelsOf(AppUser user) {
        List<JobLevel> levels = new ArrayList<>();
        for (int i = user.getJobLevel().ordinal(); i >= JobLevel.PM.ordinal(); i--) {
            JobLevel level = JobLevel.values()[i];
            if (level != user.getJobLevel() && userRepository.existsByJobLevel(level)) {
                break;
            }
            levels.add(level);
        }
        return levels;
    }

    public AppUser authenticate(String username, String password) {
        AppUser user = userRepository.findByUsernameIgnoreCase(username.trim())
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid username or password."));

        if (!user.getPassword().equals(password)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid username or password.");
        }

        return user;
    }

    public boolean isAdmin(AppUser user) {
        return user.getRole() == AppUserRole.ADMIN;
    }

    public void ensureDefaultUsers() {
        ensureUser("Admin", "Admin", AppUserRole.ADMIN, JobLevel.SALES, null);
        ensureUser("J. Kim", "password", AppUserRole.USER, JobLevel.SALES, null);
        ensureUser("D. Yoon", "password", AppUserRole.USER, JobLevel.PM, null);
        ensureUser("C. Park", "password", AppUserRole.USER, JobLevel.C_LEVEL, null);
        ensureUser("S. Lee", "password", AppUserRole.USER, JobLevel.TEAM_LEAD, ProductFamily.AUTOMATION);
        ensureUser("M. Han", "password", AppUserRole.USER, JobLevel.TEAM_LEAD, ProductFamily.ENERGY);
        ensureUser("Y. Jung", "password", AppUserRole.USER, JobLevel.SALES, ProductFamily.ENERGY);
    }

    private void ensureUser(String username, String password, AppUserRole role, JobLevel jobLevel, ProductFamily team) {
        AppUser user = userRepository.findByUsernameIgnoreCase(username).orElseGet(() -> {
            AppUser created = new AppUser();
            created.setUsername(username);
            created.setPassword(password);
            created.setRole(role);
            return created;
        });
        if (!user.hasAssignment()) {
            user.assign(jobLevel, team);
            userRepository.save(user);
        }
    }
}
