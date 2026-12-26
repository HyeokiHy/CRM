package com.example.b2bcrm.common.security;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;
import com.example.b2bcrm.user.AppUserRole;
import com.example.b2bcrm.user.UserService;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.HeadersConfigurer.FrameOptionsConfig;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.security.web.csrf.CsrfTokenRepository;
import tools.jackson.databind.json.JsonMapper;

/** 화면 파일과 로그인만 열어 두고 나머지는 모두 로그인을 요구한다. 업무 권한은 각 서비스가 확인한다. */
@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        SecurityContextRepository contextRepository,
        CsrfTokenRepository csrfTokenRepository,
        UserService userService,
        JsonMapper jsonMapper
    ) throws Exception {
        return http
            .authorizeHttpRequests(requests -> requests
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers(HttpMethod.GET, "/", "/index.html", "/*.js", "/*.css", "/favicon.ico").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/session").permitAll()
                .requestMatchers("/h2-console/**").hasRole(AppUserRole.ADMIN.name())
                .anyRequest().authenticated())
            .addFilterBefore(new SessionUserFilter(userService), AuthorizationFilter.class)
            .securityContext(context -> context.securityContextRepository(contextRepository))
            .csrf(csrf -> csrf
                .spa()
                .csrfTokenRepository(csrfTokenRepository)
                .ignoringRequestMatchers("/h2-console/**"))
            // H2 콘솔은 자기 화면 안에 프레임을 쓴다.
            .headers(headers -> headers.frameOptions(FrameOptionsConfig::sameOrigin))
            .requestCache(cache -> cache.disable())
            .logout(logout -> logout.disable())
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((request, response, error) ->
                    writeError(jsonMapper, response, HttpStatus.UNAUTHORIZED, "Log in to continue."))
                .accessDeniedHandler((request, response, error) ->
                    writeError(jsonMapper, response, HttpStatus.FORBIDDEN, error instanceof CsrfException
                        ? "Request refused. Reload the page and try again." : error.getMessage())))
            .build();
    }

    @Bean
    SecurityContextRepository securityContextRepository() {
        return new HttpSessionSecurityContextRepository();
    }

    /** 다른 사이트가 사용자 몰래 요청을 보내지 못하게, 화면이 쿠키의 토큰을 읽어 헤더로도 보낸다. */
    @Bean
    CsrfTokenRepository csrfTokenRepository() {
        return CookieCsrfTokenRepository.withHttpOnlyFalse();
    }

    private static void writeError(
        JsonMapper jsonMapper, HttpServletResponse response, HttpStatus status, String message
    ) throws IOException {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", status.value());
        body.put("error", status.getReasonPhrase());
        body.put("message", message);
        response.setStatus(status.value());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        jsonMapper.writeValue(response.getOutputStream(), body);
    }
}
