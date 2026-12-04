package com.wms.common;

import lombok.Getter;

/** 业务异常：msg 直接面向用户展示中文原因。 */
@Getter
public class BizException extends RuntimeException {
    private final int code;

    public BizException(String msg) {
        super(msg);
        this.code = 500;
    }

    public BizException(int code, String msg) {
        super(msg);
        this.code = code;
    }

    public static BizException of(String msg) {
        return new BizException(msg);
    }

    public static BizException of(String fmt, Object... args) {
        return new BizException(String.format(fmt, args));
    }
}
