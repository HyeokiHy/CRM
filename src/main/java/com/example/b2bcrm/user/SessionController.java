package com.example.b2bcrm.user;

import com.example.b2bcrm.user.dto.LoginRequest;
import com.example.b2bcrm.user.dto.UserResponse;
import com.example.b2bcrm.user.mapper.UserMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.CsrfTokenRepository;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** 로그인, 로그아웃, 지금 로그인한 사용자. */
@RestController
@RequestMapping("/api/session")
public class SessionController {

    private final UserService userService;
    private final UserMapper userMapper;
    private final SecurityContextRepository contextRepository;
    private final CsrfTokenRepository csrfTokenRepository;

    public SessionController(
        UserService userService,
        UserMapper userMapper,
        SecurityContextRepository contextRepository,
        CsrfTokenRepository csrfTokenRepository
    ) {
        this.userService = userService;
        this.userMapper = userMapper;
        this.contextRepository = contextRepository;
        this.csrfTokenRepository = csrfTokenRepository;
    }

    @GetMapping
    public UserResponse getSession() {
        return userMapper.toResponse(userService.currentUser());
    }

    /** 로그인 전에 쓰던 세션과 CSRF 토큰은 버린다. 남이 미리 심어 둔 값을 이어 쓰지 않기 위해서다. */
    @PostMapping
    public UserResponse logIn(
        @Valid @RequestBody LoginRequest login, HttpServletRequest request, HttpServletResponse response
    ) {
        AppUser user = userService.authenticate(login.username(), login.password());
        invalidateSession(request);
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(
            user.getUsername(), null, AuthorityUtils.createAuthorityList("ROLE_" + user.getRole())));
        contextRepository.saveContext(context, request, response);
        csrfTokenRepository.saveToken(csrfTokenRepository.generateToken(request), request, response);
        return userMapper.toResponse(user);
    }

    @DeleteMapping
    public ResponseEntity<Void> logOut(HttpServletRequest request) {
        invalidateSession(request);
        SecurityContextHolder.clearContext();
        return ResponseEntity.noContent().build();
    }

    private void invalidateSession(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
    }
}
