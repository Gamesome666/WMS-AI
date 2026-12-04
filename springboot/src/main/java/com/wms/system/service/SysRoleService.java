package com.wms.system.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.system.dto.RoleQuery;
import com.wms.system.dto.RoleSaveRequest;
import com.wms.system.entity.SysRole;
import com.wms.system.entity.SysRoleMenu;
import com.wms.system.entity.SysUserRole;
import com.wms.system.mapper.SysRoleMapper;
import com.wms.system.mapper.SysRoleMenuMapper;
import com.wms.system.mapper.SysUserRoleMapper;
import com.wms.system.vo.RoleVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

/** 角色管理服务。 */
@Slf4j
@Service
@RequiredArgsConstructor
public class SysRoleService {

    private static final String ADMIN_ROLE_KEY = "admin";

    private final SysRoleMapper roleMapper;
    private final SysRoleMenuMapper roleMenuMapper;
    private final SysUserRoleMapper userRoleMapper;

    // ---------------------------------------------------------------- 查询

    public PageResult<RoleVO> page(RoleQuery query) {
        Page<SysRole> page = new Page<>(query.safePageNum(), query.safePageSize());
        Page<SysRole> result = roleMapper.selectPage(page, Wrappers.<SysRole>lambdaQuery()
                .like(StringUtils.hasText(query.getRoleName()), SysRole::getRoleName, trim(query.getRoleName()))
                .like(StringUtils.hasText(query.getRoleKey()), SysRole::getRoleKey, trim(query.getRoleKey()))
                .eq(query.getStatus() != null, SysRole::getStatus, query.getStatus())
                .orderByAsc(SysRole::getRoleSort)
                .orderByAsc(SysRole::getRoleId));

        List<RoleVO> list = new ArrayList<>();
        for (SysRole role : result.getRecords()) {
            list.add(toVO(role));
        }
        return PageResult.of(result.getTotal(), list, result.getCurrent(), result.getSize());
    }

    /** 全部启用角色（下拉用，data 为数组）。 */
    public List<RoleVO> list() {
        List<SysRole> roles = roleMapper.selectList(Wrappers.<SysRole>lambdaQuery()
                .eq(SysRole::getStatus, 1)
                .orderByAsc(SysRole::getRoleSort)
                .orderByAsc(SysRole::getRoleId));
        List<RoleVO> list = new ArrayList<>();
        for (SysRole role : roles) {
            list.add(toVO(role));
        }
        return list;
    }

    public RoleVO detail(Long roleId) {
        return toVO(requireRole(roleId));
    }

    /** 角色已分配的菜单ID。 */
    public List<Long> menuIds(Long roleId) {
        requireRole(roleId);
        return roleMenuMapper.selectMenuIdsByRoleId(roleId);
    }

    // ---------------------------------------------------------------- 写入

    @Transactional(rollbackFor = Exception.class)
    public Long create(RoleSaveRequest request) {
        String roleKey = trim(request.getRoleKey());
        if (!StringUtils.hasText(roleKey)) {
            throw BizException.of("角色标识不能为空");
        }
        checkRoleKeyUnique(roleKey, null);

        SysRole role = new SysRole();
        role.setRoleName(trim(request.getRoleName()));
        role.setRoleKey(roleKey);
        role.setRoleSort(request.getRoleSort() == null ? 0 : request.getRoleSort());
        role.setStatus(request.getStatus() == null ? 1 : request.getStatus());
        role.setRemark(request.getRemark());
        role.setDelFlag(0);
        roleMapper.insert(role);
        return role.getRoleId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(RoleSaveRequest request) {
        Long roleId = request.getRoleId();
        if (roleId == null) {
            throw BizException.of("角色ID不能为空");
        }
        SysRole exists = requireRole(roleId);

        String roleKey = trim(request.getRoleKey());
        if (StringUtils.hasText(roleKey) && !roleKey.equals(exists.getRoleKey())) {
            if (ADMIN_ROLE_KEY.equals(exists.getRoleKey())) {
                throw BizException.of("超级管理员角色标识禁止修改");
            }
            checkRoleKeyUnique(roleKey, roleId);
        }

        SysRole update = new SysRole();
        update.setRoleId(roleId);
        update.setRoleName(trim(request.getRoleName()));
        update.setRoleKey(StringUtils.hasText(roleKey) ? roleKey : exists.getRoleKey());
        update.setRoleSort(request.getRoleSort());
        update.setStatus(request.getStatus());
        update.setRemark(request.getRemark());
        roleMapper.updateById(update);
    }

    /** 删除角色：禁止删除 admin，先清理用户角色 / 角色菜单关联。 */
    @Transactional(rollbackFor = Exception.class)
    public void delete(Long roleId) {
        SysRole role = requireRole(roleId);
        if (ADMIN_ROLE_KEY.equals(role.getRoleKey())) {
            throw BizException.of("超级管理员角色禁止删除");
        }
        roleMenuMapper.delete(Wrappers.<SysRoleMenu>lambdaQuery().eq(SysRoleMenu::getRoleId, roleId));
        userRoleMapper.delete(Wrappers.<SysUserRole>lambdaQuery().eq(SysUserRole::getRoleId, roleId));
        roleMapper.deleteById(roleId);
    }

    /** 全量覆盖角色菜单：先删后插，同一事务内完成。 */
    @Transactional(rollbackFor = Exception.class)
    public void assignMenus(Long roleId, List<Long> menuIds) {
        requireRole(roleId);
        roleMenuMapper.delete(Wrappers.<SysRoleMenu>lambdaQuery().eq(SysRoleMenu::getRoleId, roleId));
        if (menuIds == null || menuIds.isEmpty()) {
            return;
        }
        for (Long menuId : new LinkedHashSet<>(menuIds)) {
            if (menuId == null) {
                continue;
            }
            roleMenuMapper.insert(new SysRoleMenu(roleId, menuId));
        }
    }

    // ---------------------------------------------------------------- 内部

    private void checkRoleKeyUnique(String roleKey, Long excludeRoleId) {
        Long count = roleMapper.selectCount(Wrappers.<SysRole>lambdaQuery()
                .eq(SysRole::getRoleKey, roleKey)
                .ne(excludeRoleId != null, SysRole::getRoleId, excludeRoleId));
        if (count != null && count > 0) {
            throw BizException.of("角色标识 [" + roleKey + "] 已存在");
        }
    }

    private SysRole requireRole(Long roleId) {
        if (roleId == null) {
            throw BizException.of("角色ID不能为空");
        }
        SysRole role = roleMapper.selectById(roleId);
        if (role == null) {
            throw BizException.of("角色不存在或已被删除");
        }
        return role;
    }

    private RoleVO toVO(SysRole role) {
        RoleVO vo = new RoleVO();
        vo.setRoleId(role.getRoleId());
        vo.setRoleName(role.getRoleName());
        vo.setRoleKey(role.getRoleKey());
        vo.setRoleSort(role.getRoleSort());
        vo.setStatus(role.getStatus());
        vo.setRemark(role.getRemark());
        vo.setCreateTime(role.getCreateTime());
        return vo;
    }

    private static String trim(String value) {
        return value == null ? null : value.trim();
    }
}
