package com.example.b2bcrm;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.security.autoconfigure.UserDetailsServiceAutoConfiguration;
import org.springframework.scheduling.annotation.EnableAsync;

/** 사용자는 app_users에서 직접 확인하므로 Spring Security가 만드는 임시 사용자는 쓰지 않는다. */
@SpringBootApplication(exclude = UserDetailsServiceAutoConfiguration.class)
@EnableAsync
public class B2bCrmApplication {

    public static void main(String[] args) {
        SpringApplication.run(B2bCrmApplication.class, args);
    }
}
