package com.example.b2bcrm;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class B2bCrmApplication {

    public static void main(String[] args) {
        SpringApplication.run(B2bCrmApplication.class, args);
    }
}
