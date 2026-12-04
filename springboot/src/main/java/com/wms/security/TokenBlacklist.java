package com.wms.security;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/** JWT 退出黑名单。 */
@Data
@TableName("sys_token_blacklist")
public class TokenBlacklist {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String tokenHash;
    private Long userId;
    private String username;
    private LocalDateTime expireTime;
    private LocalDateTime createTime;
}
