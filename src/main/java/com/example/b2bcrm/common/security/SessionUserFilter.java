package com.example.b2bcrm.common.security;

import java.io.IOException;
import java.util.Optional;
import com.example.b2bcrm.user.AppUser;
import com.example.b2bcrm.user.UserService;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

/** 비밀번호가 바뀌기 전에 시작한 세션은 끝내고, 임시 비밀번호를 쓰는 사용자는 비밀번호부터 바꾸게 한다. */
class SessionUserFilter extends OncePerRequestFilter {

    private static final String SESSION_PATH = "/api/session";

    private final UserService userService;

    SessionUserFilter(UserService userService) {
        this.userService = userService;
    }

    /** 화면 파일은 누구나 받으므로 확인하지 않는다. */
    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getServletPath();
        return !path.startsWith("/api/") && !path.startsWith("/h2-console");
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request, HttpServletResponse response, FilterChain chain
    ) throws ServletException, IOException {
        if (SecurityContextHolder.getContext().getAuthentication() instanceof UsernamePasswordAuthenticationToken login) {
            Optional<AppUser> user = userService.findByUsername(login.getName())
                .filter(found -> login.getDetails().equals(found.getPasswordVersion()));
            if (user.isEmpty()) {
                endSession(request);
            } else if (user.get().isPasswordChangeRequired() && !request.getServletPath().startsWith(SESSION_PATH)) {
                throw new AccessDeniedException("Change your password to continue.");
            }
        }
        chain.doFilter(request, response);
    }

    private void endSession(HttpServletRequest request) {
        SecurityContextHolder.clearContext();
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
    }
}
