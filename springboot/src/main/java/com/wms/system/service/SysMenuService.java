package com.wms.system.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wms.common.BizException;
import com.wms.system.dto.MenuSaveRequest;
import com.wms.system.entity.SysMenu;
import com.wms.system.entity.SysRoleMenu;
import com.wms.system.mapper.SysMenuMapper;
import com.wms.system.mapper.SysRoleMenuMapper;
import com.wms.system.vo.MenuVO;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 菜单管理服务（菜单表无 del_flag，删除为物理删除）。 */
@Slf4j
@Service
@RequiredArgsConstructor
public class SysMenuService {

    private static final int MAX_TREE_DEPTH = 10;

    private final SysMenuMapper menuMapper;
    private final SysRoleMenuMapper roleMenuMapper;

    // ---------------------------------------------------------------- 查询

    /** 全量菜单树（管理页）。 */
    public List<MenuVO> tree() {
        List<SysMenu> flat = menuMapper.selectList(Wrappers.<SysMenu>lambdaQuery()
                .orderByAsc(SysMenu::getParentId)
                .orderByAsc(SysMenu::getOrderNum)
                .orderByAsc(SysMenu::getMenuId));

        Map<Long, SysMenu> byId = new LinkedHashMap<>();
        for (SysMenu menu : flat) {
            if (menu.getMenuId() != null) {
                byId.put(menu.getMenuId(), menu);
            }
        }
        Map<Long, List<SysMenu>> childrenOf = new HashMap<>();
        List<SysMenu> roots = new ArrayList<>();
        for (SysMenu menu : flat) {
            Long parentId = menu.getParentId();
            if (parentId == null || parentId == 0L || !byId.containsKey(parentId)) {
                roots.add(menu);
            } else {
                childrenOf.computeIfAbsent(parentId, k -> new ArrayList<>()).add(menu);
            }
        }
        Comparator<SysMenu> byOrder = Comparator
                .comparingInt((SysMenu m) -> m.getOrderNum() == null ? 0 : m.getOrderNum())
                .thenComparingLong(m -> m.getMenuId() == null ? 0L : m.getMenuId());
        roots.sort(byOrder);
        childrenOf.values().forEach(list -> list.sort(byOrder));

        List<MenuVO> result = new ArrayList<>();
        for (SysMenu root : roots) {
            result.add(toVO(root, childrenOf, 0));
        }
        return result;
    }

    public MenuVO detail(Long menuId) {
        MenuVO vo = toVO(requireMenu(menuId), new HashMap<>(), 0);
        vo.setChildren(new ArrayList<>());
        return vo;
    }

    // ---------------------------------------------------------------- 写入

    @Transactional(rollbackFor = Exception.class)
    public Long create(MenuSaveRequest request) {
        Long parentId = request.getParentId() == null ? 0L : request.getParentId();
        if (parentId != 0L) {
            requireMenu(parentId);
        }
        SysMenu menu = new SysMenu();
        applyRequest(menu, request);
        menu.setParentId(parentId);
        menuMapper.insert(menu);
        return menu.getMenuId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(MenuSaveRequest request) {
        Long menuId = request.getMenuId();
        if (menuId == null) {
            throw BizException.of("菜单ID不能为空");
        }
        requireMenu(menuId);

        Long parentId = request.getParentId() == null ? 0L : request.getParentId();
        if (parentId.equals(menuId)) {
            throw BizException.of("上级菜单不能选择自身");
        }
        if (parentId != 0L) {
            requireMenu(parentId);
            if (isDescendant(menuId, parentId)) {
                throw BizException.of("上级菜单不能选择自己的子菜单");
            }
        }

        SysMenu update = new SysMenu();
        update.setMenuId(menuId);
        applyRequest(update, request);
        update.setParentId(parentId);
        menuMapper.updateById(update);
    }

    /** 删除菜单：存在子菜单时拒绝；同时清理角色菜单关联。 */
    @Transactional(rollbackFor = Exception.class)
    public void delete(Long menuId) {
        requireMenu(menuId);
        if (menuMapper.countChildren(menuId) > 0) {
            throw BizException.of("存在子菜单，无法删除");
        }
        roleMenuMapper.delete(Wrappers.<SysRoleMenu>lambdaQuery().eq(SysRoleMenu::getMenuId, menuId));
        menuMapper.deleteById(menuId);
    }

    // ---------------------------------------------------------------- 内部

    private void applyRequest(SysMenu menu, MenuSaveRequest request) {
        menu.setMenuName(request.getMenuName() == null ? null : request.getMenuName().trim());
        menu.setOrderNum(request.getOrderNum() == null ? 0 : request.getOrderNum());
        menu.setPath(request.getPath() == null ? "" : request.getPath().trim());
        menu.setComponent(request.getComponent());
        menu.setQuery(request.getQuery());
        menu.setIsFrame(request.getIsFrame() == null ? 0 : request.getIsFrame());
        menu.setIsCache(request.getIsCache() == null ? 1 : request.getIsCache());
        String menuType = StringUtils.hasText(request.getMenuType()) ? request.getMenuType().trim() : "C";
        if (!"M".equals(menuType) && !"C".equals(menuType) && !"F".equals(menuType)) {
            throw BizException.of("菜单类型只能是 M（目录）、C（菜单）或 F（按钮）");
        }
        menu.setMenuType(menuType);
        menu.setVisible(request.getVisible() == null ? 1 : request.getVisible());
        menu.setStatus(request.getStatus() == null ? 1 : request.getStatus());
        menu.setPerms(request.getPerms());
        menu.setIcon(StringUtils.hasText(request.getIcon()) ? request.getIcon() : "#");
        menu.setRedirect(request.getRedirect());
    }

    /** 判断 candidate 是否为 menuId 的后代，防止把父节点挂到自己的子节点下。 */
    private boolean isDescendant(Long menuId, Long candidateId) {
        Long cursor = candidateId;
        int guard = 0;
        while (cursor != null && cursor != 0L && guard++ < 64) {
            if (cursor.equals(menuId)) {
                return true;
            }
            SysMenu parent = menuMapper.selectById(cursor);
            cursor = parent == null ? null : parent.getParentId();
        }
        return false;
    }

    private SysMenu requireMenu(Long menuId) {
        if (menuId == null) {
            throw BizException.of("菜单ID不能为空");
        }
        SysMenu menu = menuMapper.selectById(menuId);
        if (menu == null) {
            throw BizException.of("菜单不存在");
        }
        return menu;
    }

    private MenuVO toVO(SysMenu menu, Map<Long, List<SysMenu>> childrenOf, int depth) {
        MenuVO vo = new MenuVO();
        vo.setMenuId(menu.getMenuId());
        vo.setMenuName(menu.getMenuName());
        vo.setParentId(menu.getParentId());
        vo.setOrderNum(menu.getOrderNum());
        vo.setPath(menu.getPath());
        vo.setComponent(menu.getComponent());
        vo.setQuery(menu.getQuery());
        vo.setIsFrame(menu.getIsFrame());
        vo.setIsCache(menu.getIsCache());
        vo.setMenuType(menu.getMenuType());
        vo.setVisible(menu.getVisible());
        vo.setStatus(menu.getStatus());
        vo.setPerms(menu.getPerms());
        vo.setIcon(menu.getIcon());
        vo.setRedirect(menu.getRedirect());
        vo.setCreateTime(menu.getCreateTime());

        if (depth < MAX_TREE_DEPTH) {
            List<SysMenu> kids = childrenOf.get(menu.getMenuId());
            if (kids != null && !kids.isEmpty()) {
                List<MenuVO> children = new ArrayList<>();
                for (SysMenu kid : kids) {
                    children.add(toVO(kid, childrenOf, depth + 1));
                }
                vo.setChildren(children);
            }
        }
        return vo;
    }
}
