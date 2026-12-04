package com.wms.system.vo;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;

/** 登录日志展示对象。 */
@Data
public class LoginLogVO {

    private Long id;

    private String username;

    private String ip;

    private String userAgent;

    /** 1成功 0失败 */
    private Integer status;

    private String msg;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;
}
