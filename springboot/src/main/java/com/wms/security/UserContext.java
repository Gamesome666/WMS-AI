package com.wms.security;

import com.wms.common.BizException;

/** 登录态上下文。 */
public final class UserContext {

    private static final ThreadLocal<LoginUser> HOLDER = new ThreadLocal<>();

    private UserContext() {
    }

    public static void set(LoginUser user) {
        HOLDER.set(user);
    }

    public static LoginUser get() {
        return HOLDER.get();
    }

    public static void clear() {
        HOLDER.remove();
    }

    public static LoginUser require() {
        LoginUser u = HOLDER.get();
        if (u == null) {
            throw new BizException(401, "未登录或登录已失效");
        }
        return u;
    }

    public static Long userId() {
        return require().getUserId();
    }

    public static String username() {
        LoginUser u = HOLDER.get();
        return u == null ? "system" : u.getUsername();
    }
}
