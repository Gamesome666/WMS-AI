package com.wms.system.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

import java.util.List;

/**
 * 用户新增 / 修改请求。
 * <p>PUT 时 password 为空表示不修改密码。</p>
 */
@Data
public class UserSaveRequest {

    /** 新增时为空，修改时必填 */
    private Long userId;

    @NotBlank(message = "登录账号不能为空")
    private String username;

    /** 明文密码，后端 BCrypt 加密后入库 */
    private String password;

    private String nickname;

    private String deptName;

    private String email;

    private String phone;

    /** 0未知 1男 2女 */
    private String sex;

    /** 1正常 0停用 */
    private Integer status;

    private String remark;

    /** 角色ID集合，全量覆盖 */
    private List<Long> roleIds;
}
