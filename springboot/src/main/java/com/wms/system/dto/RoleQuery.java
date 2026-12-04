package com.wms.system.dto;

import com.wms.common.PageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

/** 角色分页查询条件。 */
@Data
@EqualsAndHashCode(callSuper = true)
public class RoleQuery extends PageQuery {

    /** 角色名称，模糊匹配 */
    private String roleName;

    /** 角色标识，模糊匹配 */
    private String roleKey;

    /** 1正常 0停用 */
    private Integer status;
}
