package com.example.b2bcrm.user;

import java.security.SecureRandom;
import java.util.Map;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.springframework.security.crypto.password.DelegatingPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.crypto.password.Pbkdf2PasswordEncoder;
import org.springframework.stereotype.Component;

/** 비밀번호를 솔트가 포함된 PBKDF2 해시로 바꾸고 대조한다. */
@Component
public class PasswordHasher {

    public static final int MIN_LENGTH = 8;
    public static final int MAX_LENGTH = 120;

    private static final Pattern HASH = Pattern.compile("\\{pbkdf2}[0-9a-f]{96}");

    /** 헷갈리기 쉬운 0, O, 1, l, I는 뺀다. */
    private static final String TEMPORARY_CHARACTERS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
    private static final int TEMPORARY_LENGTH = 12;

    private final SecureRandom random = new SecureRandom();
    private final PasswordEncoder encoder = new DelegatingPasswordEncoder(
        "pbkdf2", Map.of("pbkdf2", Pbkdf2PasswordEncoder.defaultsForSpringSecurity_v5_8()));
    private final String unknownUserHash = hash("unknown user");

    public String hash(String password) {
        return encoder.encode(password);
    }

    public boolean matches(String password, String hash) {
        return encoder.matches(password, hash);
    }

    /** 없는 사용자도 같은 시간이 걸리게 해서 응답 시간으로 계정 존재를 알 수 없게 한다. */
    public void matchUnknownUser(String password) {
        encoder.matches(password, unknownUserHash);
    }

    public boolean isHash(String value) {
        return HASH.matcher(value).matches();
    }

    public String newTemporaryPassword() {
        return random.ints(TEMPORARY_LENGTH, 0, TEMPORARY_CHARACTERS.length())
            .mapToObj(index -> String.valueOf(TEMPORARY_CHARACTERS.charAt(index)))
            .collect(Collectors.joining());
    }
}
