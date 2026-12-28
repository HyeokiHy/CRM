package com.example.b2bcrm.user;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;
import com.example.b2bcrm.history.ChangeAction;
import com.example.b2bcrm.history.ChangeRecorder;
import com.example.b2bcrm.product.ProductFamily;
import com.example.b2bcrm.user.dto.PasswordChangeRequest;
import com.example.b2bcrm.user.dto.TemporaryPasswordResponse;
import com.example.b2bcrm.user.dto.UserAssignRequest;
import com.example.b2bcrm.user.dto.UserCreateRequest;
import com.example.b2bcrm.user.dto.UserResponse;
import com.example.b2bcrm.user.mapper.UserMapper;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class UserService {

    private final AppUserRepository userRepository;
    private final UserMapper userMapper;
    private final PasswordHasher passwordHasher;
    private final LoginAttempts loginAttempts;
    private final ChangeRecorder changeRecorder;

    public UserService(
        AppUserRepository userRepository,
        UserMapper userMapper,
        PasswordHasher passwordHasher,
        LoginAttempts loginAttempts,
        ChangeRecorder changeRecorder
    ) {
        this.userRepository = userRepository;
        this.userMapper = userMapper;
        this.passwordHasher = passwordHasher;
        this.loginAttempts = loginAttempts;
        this.changeRecorder = changeRecorder;
    }

    @Transactional
    public UserResponse createUser(UserCreateRequest request) {
        requireUserAdmin();
        String username = request.getUsername().trim();
        if (userRepository.existsByUsernameIgnoreCase(username)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Username already exists.");
        }

        AppUser user = userMapper.toEntity(request);
        user.changePassword(passwordHasher.hash(request.getPassword()), true);
        userRepository.save(user);
        changeRecorder.recordChange(
            ChangeAction.USER_CREATED, null, user.getUsername(), Map.of(), assignmentOf(user));
        return userMapper.toResponse(user);
    }

    public List<UserResponse> findUsers() {
        requireUserAdmin();
        return userRepository.findAllByOrderByUsername().stream().map(userMapper::toResponse).toList();
    }

    @Transactional
    public UserResponse assignUser(Long id, UserAssignRequest request) {
        requireUserAdmin();
        AppUser user = getUser(id);
        Map<String, String> before = assignmentOf(user);
        user.assign(request.jobLevel(), request.team());
        userRepository.save(user);
        changeRecorder.recordChange(
            ChangeAction.USER_ASSIGNED, null, user.getUsername(), before, assignmentOf(user));
        return userMapper.toResponse(user);
    }

    private Map<String, String> assignmentOf(AppUser user) {
        Map<String, String> assignment = new LinkedHashMap<>();
        assignment.put("jobLevel", user.getJobLevel().name());
        assignment.put("team", user.getTeam() == null ? null : user.getTeam().name());
        return assignment;
    }

    /** 임시 비밀번호로 바꾸고 잠금을 푼다. 그 사용자가 열어 둔 세션은 모두 끝난다. */
    @Transactional
    public TemporaryPasswordResponse resetPassword(Long id) {
        requireUserAdmin();
        AppUser user = getUser(id);
        if (user.getId().equals(currentUser().getId())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Use Change password for your own account.");
        }
        String temporaryPassword = passwordHasher.newTemporaryPassword();
        user.changePassword(passwordHasher.hash(temporaryPassword), true);
        userRepository.save(user);
        changeRecorder.recordEvent(ChangeAction.PASSWORD_RESET, null, user.getUsername());
        loginAttempts.reset(id);
        return new TemporaryPasswordResponse(temporaryPassword);
    }

    /** 열려 있는 화면을 남이 써도 현재 비밀번호를 모르면 바꿀 수 없다. 틀린 횟수는 로그인 실패와 함께 센다. */
    @Transactional
    public AppUser changePassword(PasswordChangeRequest request) {
        AppUser user = currentUser();
        if (!matchesPassword(user, request.currentPassword())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Current password is incorrect.");
        }
        if (request.newPassword().equals(request.currentPassword())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose a password different from the current one.");
        }
        user.changePassword(passwordHasher.hash(request.newPassword()), false);
        changeRecorder.recordEvent(ChangeAction.PASSWORD_CHANGED, null, user.getUsername());
        return userRepository.save(user);
    }

    private boolean matchesPassword(AppUser user, String password) {
        return loginAttempts.verify(user.getId(), () -> passwordHasher.matches(password, user.getPassword()));
    }

    private AppUser getUser(Long id) {
        return userRepository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found."));
    }

    private void requireUserAdmin() {
        if (!isAdmin(currentUser())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Only an admin can manage users.");
        }
    }

    /** 지금 로그인한 사용자. 매번 DB에서 읽으므로 직급이나 팀이 바뀌면 다시 로그인하지 않아도 반영된다. */
    public AppUser currentUser() {
        String username = SecurityContextHolder.getContext().getAuthentication().getName();
        return findByUsername(username)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Log in to continue."));
    }

    public Optional<AppUser> findByUsername(String username) {
        return userRepository.findByUsernameIgnoreCase(username.trim());
    }

    /** 본인과 같은 팀 동료의 사용자명. 팀이 없으면 본인뿐이다. */
    public List<String> usernamesInTeamOf(AppUser user) {
        return user.getTeam() == null
            ? List.of(user.getUsername())
            : userRepository.findByTeam(user.getTeam()).stream().map(AppUser::getUsername).toList();
    }

    /** 팀이 있는 사용자의 팀. 사용자명은 소문자다. */
    public Map<String, ProductFamily> teamsByUsername() {
        return userRepository.findAll().stream()
            .filter(user -> user.getTeam() != null)
            .collect(Collectors.toMap(user -> user.getUsername().toLowerCase(Locale.ROOT), AppUser::getTeam));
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
        Optional<AppUser> user = findByUsername(username);
        if (user.isEmpty()) {
            passwordHasher.matchUnknownUser(password);
        }
        return user
            .filter(found -> matchesPassword(found, password))
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid username or password."));
    }

    public boolean isAdmin(AppUser user) {
        return user.getRole() == AppUserRole.ADMIN;
    }

    /** 이전 버전이 평문으로 저장한 비밀번호를 해시로 바꾼다. */
    public void hashPlainPasswords() {
        List<AppUser> plainUsers = userRepository.findAll().stream()
            .filter(user -> !passwordHasher.isHash(user.getPassword()))
            .toList();
        plainUsers.forEach(user -> user.setPassword(passwordHasher.hash(user.getPassword())));
        userRepository.saveAll(plainUsers);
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
            created.setPassword(passwordHasher.hash(password));
            created.setRole(role);
            return created;
        });
        if (!user.hasAssignment()) {
            user.assign(jobLevel, team);
            userRepository.save(user);
        }
    }
}
