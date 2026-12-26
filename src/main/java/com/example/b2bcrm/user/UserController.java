package com.example.b2bcrm.user;

import java.net.URI;
import java.util.List;
import jakarta.validation.Valid;
import com.example.b2bcrm.user.dto.UserAssignRequest;
import com.example.b2bcrm.user.dto.UserCreateRequest;
import com.example.b2bcrm.user.dto.UserListRequest;
import com.example.b2bcrm.user.dto.UserResponse;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/users")
@SuppressWarnings("unused")
public class UserController {

    private final UserService userService;

    public UserController(UserService userService) {
        this.userService = userService;
    }

    /** 조회지만 관리자 로그인 정보를 본문으로 받기 위해 POST를 쓴다. */
    @PostMapping("/list")
    public List<UserResponse> listUsers(@Valid @RequestBody UserListRequest request) {
        return userService.findUsers(request);
    }

    @PatchMapping("/{id}/assignment")
    public UserResponse assignUser(@PathVariable Long id, @Valid @RequestBody UserAssignRequest request) {
        return userService.assignUser(id, request);
    }

    @PostMapping
    public ResponseEntity<UserResponse> createUser(@Valid @RequestBody UserCreateRequest request) {
        UserResponse created = userService.createUser(request);
        return ResponseEntity
            .created(URI.create("/api/users/" + created.getId()))
            .body(created);
    }
}
