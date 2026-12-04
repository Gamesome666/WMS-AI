package com.wms.system.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

/** 角色新增 / 修改请求。 */
@Data
public class RoleSaveRequest {

    /** 新增时为空，修改时必填 */
    private Long roleId;

    @NotBlank(message = "角色名称不能为空")
    private String roleName;

    @NotBlank(message = "角色标识不能为空")
    private String roleKey;

    private Integer roleSort;

    /** 1正常 0停用 */
    private Integer status;

    private String remark;
}
