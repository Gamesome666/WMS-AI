package com.wms.system.dto;

import com.wms.common.PageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

/** 用户分页查询条件。 */
@Data
@EqualsAndHashCode(callSuper = true)
public class UserQuery extends PageQuery {

    /** 登录账号，模糊匹配 */
    private String username;

    /** 昵称，模糊匹配 */
    private String nickname;

    /** 1正常 0停用 */
    private Integer status;

    /** 部门，模糊匹配 */
    private String deptName;
}
