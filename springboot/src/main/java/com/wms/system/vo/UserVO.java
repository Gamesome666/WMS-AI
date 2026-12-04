package com.wms.system.vo;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

/** 用户展示对象（不含密码）。 */
@Data
public class UserVO {

    private Long userId;

    private String username;

    private String nickname;

    private String deptName;

    private String email;

    private String phone;

    /** 0未知 1男 2女 */
    private String sex;

    private String avatar;

    /** 1正常 0停用 */
    private Integer status;

    private String loginIp;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime loginDate;

    private String remark;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    /** 角色ID集合 */
    private List<Long> roleIds = new ArrayList<>();

    /** 角色名称集合（列表直接展示） */
    private List<String> roleNames = new ArrayList<>();
}
