package com.wms.security;

import lombok.Data;

import java.util.HashSet;
import java.util.Set;

/** 当前请求的登录用户（存放在 ThreadLocal）。 */
@Data
public class LoginUser {
    private Long userId;
    private String username;
    private String nickname;
    private Set<String> roles = new HashSet<>();
    private Set<String> permissions = new HashSet<>();
}
