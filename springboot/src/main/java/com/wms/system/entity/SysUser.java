package com.wms.system.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 用户表 sys_user。
 * <p>密码永不出现在响应体中（登录/用户详情统一走 VO）。</p>
 */
@Data
@TableName("sys_user")
public class SysUser {

    @TableId(type = IdType.AUTO)
    private Long userId;

    /** 登录账号（唯一） */
    private String username;

    /** BCrypt 密码 */
    @JsonIgnore
    private String password;

    private String nickname;

    /** 部门 */
    private String deptName;

    private String email;

    private String phone;

    /** 性别 0未知 1男 2女 */
    private String sex;

    private String avatar;

    /** 1正常 0停用 */
    private Integer status;

    private String loginIp;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime loginDate;

    private String remark;

    /** 逻辑删除 0存在 1删除（全局 logic-delete-field 生效） */
    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
