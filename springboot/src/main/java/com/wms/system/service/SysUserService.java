package com.wms.system.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.system.dto.ResetPasswordRequest;
import com.wms.system.dto.UserQuery;
import com.wms.system.dto.UserSaveRequest;
import com.wms.system.entity.SysRole;
import com.wms.system.entity.SysUser;
import com.wms.system.entity.SysUserRole;
import com.wms.system.mapper.SysRoleMapper;
import com.wms.system.mapper.SysUserMapper;
import com.wms.system.mapper.SysUserRoleMapper;
import com.wms.system.vo.UserVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;

/** 用户管理服务。 */
@Slf4j
@Service
@RequiredArgsConstructor
public class SysUserService {

    private static final String ADMIN_USERNAME = "admin";

    private final SysUserMapper userMapper;
    private final SysUserRoleMapper userRoleMapper;
    private final SysRoleMapper roleMapper;
    private final PasswordEncoder passwordEncoder;

    // ---------------------------------------------------------------- 查询

    public PageResult<UserVO> page(UserQuery query) {
        Page<SysUser> page = new Page<>(query.safePageNum(), query.safePageSize());
        com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<SysUser> wrapper =
                Wrappers.<SysUser>lambdaQuery()
                        .like(StringUtils.hasText(query.getUsername()), SysUser::getUsername, trim(query.getUsername()))
                        .like(StringUtils.hasText(query.getNickname()), SysUser::getNickname, trim(query.getNickname()))
                        .like(StringUtils.hasText(query.getDeptName()), SysUser::getDeptName, trim(query.getDeptName()))
                        .eq(query.getStatus() != null, SysUser::getStatus, query.getStatus())
                        .orderByAsc(SysUser::getUserId);

        Page<SysUser> result = userMapper.selectPage(page, wrapper);
        List<UserVO> list = new ArrayList<>();
        for (SysUser user : result.getRecords()) {
            list.add(toVO(user));
        }
        return PageResult.of(result.getTotal(), list, result.getCurrent(), result.getSize());
    }

    /** 详情：{user:{...}, roleIds:[...]} */
    public Map<String, Object> detail(Long userId) {
        SysUser user = requireUser(userId);
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("user", toVO(user));
        data.put("roleIds", userRoleMapper.selectRoleIdsByUserId(userId));
        return data;
    }

    // ---------------------------------------------------------------- 写入

    @Transactional(rollbackFor = Exception.class)
    public Long create(UserSaveRequest request) {
        String username = trim(request.getUsername());
        if (!StringUtils.hasText(username)) {
            throw BizException.of("登录账号不能为空");
        }
        if (!StringUtils.hasText(request.getPassword())) {
            throw BizException.of("新增用户必须设置登录密码");
        }
        if (userMapper.countByUsernameIncludeDeleted(username) > 0) {
            throw BizException.of("登录账号 [" + username + "] 已存在");
        }

        SysUser user = new SysUser();
        user.setUsername(username);
        user.setPassword(passwordEncoder.encode(request.getPassword()));
        user.setNickname(request.getNickname() == null ? "" : request.getNickname());
        user.setDeptName(request.getDeptName());
        user.setEmail(request.getEmail());
        user.setPhone(request.getPhone());
        user.setSex(StringUtils.hasText(request.getSex()) ? request.getSex() : "0");
        user.setStatus(request.getStatus() == null ? 1 : request.getStatus());
        user.setRemark(request.getRemark());
        user.setDelFlag(0);
        userMapper.insert(user);

        replaceRoles(user.getUserId(), request.getRoleIds());
        return user.getUserId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(UserSaveRequest request) {
        Long userId = request.getUserId();
        if (userId == null) {
            throw BizException.of("用户ID不能为空");
        }
        SysUser exists = requireUser(userId);

        String username = trim(request.getUsername());
        if (!StringUtils.hasText(username)) {
            throw BizException.of("登录账号不能为空");
        }
        if (!username.equals(exists.getUsername()) && userMapper.countByUsernameExcludeId(username, userId) > 0) {
            throw BizException.of("登录账号 [" + username + "] 已存在");
        }

        SysUser update = new SysUser();
        update.setUserId(userId);
        update.setUsername(username);
        update.setNickname(request.getNickname() == null ? "" : request.getNickname());
        update.setDeptName(request.getDeptName());
        update.setEmail(request.getEmail());
        update.setPhone(request.getPhone());
        update.setSex(request.getSex());
        update.setStatus(request.getStatus());
        update.setRemark(request.getRemark());
        if (StringUtils.hasText(request.getPassword())) {
            update.setPassword(passwordEncoder.encode(request.getPassword()));
        }
        userMapper.updateById(update);

        if (request.getRoleIds() != null) {
            replaceRoles(userId, request.getRoleIds());
        }
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long userId) {
        SysUser user = requireUser(userId);
        if (ADMIN_USERNAME.equalsIgnoreCase(user.getUsername())) {
            throw BizException.of("超级管理员账号禁止删除");
        }
        // 全局 logic-delete-field 生效，此处为 UPDATE del_flag = 1
        userMapper.deleteById(userId);
        userRoleMapper.delete(Wrappers.<SysUserRole>lambdaQuery().eq(SysUserRole::getUserId, userId));
    }

    public void changeStatus(Long userId, Integer status) {
        if (status == null || (status != 0 && status != 1)) {
            throw BizException.of("状态值只能是 0（停用）或 1（正常）");
        }
        requireUser(userId);
        SysUser update = new SysUser();
        update.setUserId(userId);
        update.setStatus(status);
        userMapper.updateById(update);
    }

    public void resetPassword(Long userId, ResetPasswordRequest request) {
        if (!StringUtils.hasText(request.getPassword())) {
            throw BizException.of("新密码不能为空");
        }
        requireUser(userId);
        SysUser update = new SysUser();
        update.setUserId(userId);
        update.setPassword(passwordEncoder.encode(request.getPassword()));
        userMapper.updateById(update);
    }

    // ---------------------------------------------------------------- 内部

    private void replaceRoles(Long userId, List<Long> roleIds) {
        userRoleMapper.delete(Wrappers.<SysUserRole>lambdaQuery().eq(SysUserRole::getUserId, userId));
        if (roleIds == null || roleIds.isEmpty()) {
            return;
        }
        for (Long roleId : new LinkedHashSet<>(roleIds)) {
            if (roleId == null) {
                continue;
            }
            userRoleMapper.insert(new SysUserRole(userId, roleId));
        }
    }

    private SysUser requireUser(Long userId) {
        if (userId == null) {
            throw BizException.of("用户ID不能为空");
        }
        SysUser user = userMapper.selectById(userId);
        if (user == null) {
            throw BizException.of("用户不存在或已被删除");
        }
        return user;
    }

    private UserVO toVO(SysUser user) {
        UserVO vo = new UserVO();
        vo.setUserId(user.getUserId());
        vo.setUsername(user.getUsername());
        vo.setNickname(user.getNickname());
        vo.setDeptName(user.getDeptName());
        vo.setEmail(user.getEmail());
        vo.setPhone(user.getPhone());
        vo.setSex(user.getSex());
        vo.setAvatar(user.getAvatar());
        vo.setStatus(user.getStatus());
        vo.setLoginIp(user.getLoginIp());
        vo.setLoginDate(user.getLoginDate());
        vo.setRemark(user.getRemark());
        vo.setCreateTime(user.getCreateTime());

        List<Long> roleIds = new ArrayList<>();
        List<String> roleNames = new ArrayList<>();
        List<SysRole> roles = roleMapper.selectByUserId(user.getUserId());
        if (roles != null) {
            for (SysRole role : roles) {
                roleIds.add(role.getRoleId());
                if (role.getRoleName() != null) {
                    roleNames.add(role.getRoleName());
                }
            }
        }
        vo.setRoleIds(roleIds);
        vo.setRoleNames(roleNames);
        return vo;
    }

    private static String trim(String value) {
        return value == null ? null : value.trim();
    }
}
