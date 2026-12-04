package com.wms.system.vo;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

/** 菜单管理树节点（/api/system/menu/tree）。 */
@Data
public class MenuVO {

    private Long menuId;

    private String menuName;

    private Long parentId;

    private Integer orderNum;

    private String path;

    private String component;

    private String query;

    private Integer isFrame;

    private Integer isCache;

    /** M目录 C菜单 F按钮 */
    private String menuType;

    /** 1显示 0隐藏 */
    private Integer visible;

    /** 1正常 0停用 */
    private Integer status;

    private String perms;

    private String icon;

    private String redirect;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    private List<MenuVO> children = new ArrayList<>();
}
