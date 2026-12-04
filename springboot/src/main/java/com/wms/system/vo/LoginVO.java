package com.wms.system.vo;

import lombok.Data;

/** 登录响应：{token, tokenType, expiresIn, user}。 */
@Data
public class LoginVO {

    private String token;

    private String tokenType = "Bearer";

    /** 有效期（秒） */
    private long expiresIn;

    private LoginUserVO user;

    /** 登录响应内的精简用户信息 */
    @Data
    public static class LoginUserVO {
        private Long userId;
        private String username;
        private String nickname;
        private String avatar;
    }
}
