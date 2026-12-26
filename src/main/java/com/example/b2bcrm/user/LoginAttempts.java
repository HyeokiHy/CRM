package com.example.b2bcrm.user;

import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.BooleanSupplier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

/** 비밀번호를 연속으로 틀린 계정을 잠근다. 메모리에만 기록하므로 앱을 다시 시작하면 초기화된다. */
@Component
public class LoginAttempts {

    private final int maxFailures;
    private final Duration lockDuration;
    private final Map<Long, Attempts> attemptsByUser = new ConcurrentHashMap<>();

    public LoginAttempts(
        @Value("${crm.login.max-failures}") int maxFailures,
        @Value("${crm.login.lock-duration}") Duration lockDuration
    ) {
        if (maxFailures < 1) {
            throw new IllegalArgumentException("crm.login.max-failures must be at least 1.");
        }
        this.maxFailures = maxFailures;
        this.lockDuration = lockDuration;
    }

    /** 같은 계정의 확인은 한 번에 하나씩 한다. 동시에 여러 개를 시도해도 제한 횟수를 넘을 수 없다. */
    public boolean verify(Long userId, BooleanSupplier passwordMatches) {
        Attempts attempts = attemptsByUser.computeIfAbsent(userId, id -> new Attempts());
        synchronized (attempts) {
            if (Instant.now().isBefore(attempts.lockedUntil)) {
                throw new ResponseStatusException(
                    HttpStatus.TOO_MANY_REQUESTS, "Too many failed logins. Try again later.");
            }
            if (passwordMatches.getAsBoolean()) {
                attempts.failures = 0;
                return true;
            }
            attempts.failures++;
            if (attempts.failures >= maxFailures) {
                attempts.failures = 0;
                attempts.lockedUntil = Instant.now().plus(lockDuration);
            }
            return false;
        }
    }

    /** 관리자가 비밀번호를 초기화하면 잠금도 푼다. */
    public void reset(Long userId) {
        attemptsByUser.remove(userId);
    }

    private static class Attempts {
        private int failures;
        private Instant lockedUntil = Instant.MIN;
    }
}
