package com.wms.system.vo;

import lombok.Data;

import java.util.ArrayList;
import java.util.List;

/** 当前登录用户信息：{user, roles, permissions}。 */
@Data
public class UserInfoVO {

    private UserVO user;

    /** 角色标识数组，如 ["admin"] */
    private List<String> roles = new ArrayList<>();

    /** 权限标识数组，如 ["system:user:list"] */
    private List<String> permissions = new ArrayList<>();
}
