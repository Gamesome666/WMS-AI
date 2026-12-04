package com.wms.system.vo;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;

/** 角色展示对象。 */
@Data
public class RoleVO {

    private Long roleId;

    private String roleName;

    private String roleKey;

    private Integer roleSort;

    /** 1正常 0停用 */
    private Integer status;

    private String remark;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;
}
