package com.wms.system.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.system.dto.RoleQuery;
import com.wms.system.dto.RoleSaveRequest;
import com.wms.system.service.SysRoleService;
import com.wms.system.vo.RoleVO;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** 角色管理 /api/system/role。 */
@RestController
@RequestMapping("/api/system/role")
@RequiredArgsConstructor
public class SysRoleController {

    private final SysRoleService roleService;

    @GetMapping("/page")
    public Result<PageResult<RoleVO>> page(RoleQuery query) {
        return Result.ok(roleService.page(query));
    }

    /** 全部启用角色（下拉用）。 */
    @GetMapping("/list")
    public Result<List<RoleVO>> list() {
        return Result.ok(roleService.list());
    }

    @GetMapping("/{roleId}")
    public Result<RoleVO> detail(@PathVariable("roleId") Long roleId) {
        return Result.ok(roleService.detail(roleId));
    }

    @PostMapping
    public Result<Long> create(@RequestBody @Valid RoleSaveRequest request) {
        return Result.ok("新增成功", roleService.create(request));
    }

    @PutMapping
    public Result<Void> update(@RequestBody @Valid RoleSaveRequest request) {
        roleService.update(request);
        return Result.ok("修改成功", null);
    }

    @DeleteMapping("/{roleId}")
    public Result<Void> delete(@PathVariable("roleId") Long roleId) {
        roleService.delete(roleId);
        return Result.ok("删除成功", null);
    }

    /** 角色已分配的菜单ID，data 为数组。 */
    @GetMapping("/{roleId}/menuIds")
    public Result<List<Long>> menuIds(@PathVariable("roleId") Long roleId) {
        return Result.ok(roleService.menuIds(roleId));
    }

    /** 全量覆盖角色菜单，body: {menuIds:[...]} */
    @PutMapping("/{roleId}/menus")
    public Result<Void> assignMenus(@PathVariable("roleId") Long roleId,
                                    @RequestBody(required = false) Map<String, Object> body) {
        roleService.assignMenus(roleId, extractMenuIds(body));
        return Result.ok("保存成功", null);
    }

    /** 兼容 {menuIds:[1,2,3]} 与 {ids:[1,2,3]} 两种写法。 */
    private List<Long> extractMenuIds(Map<String, Object> body) {
        List<Long> ids = new ArrayList<>();
        if (body == null) {
            return ids;
        }
        Object raw = body.containsKey("menuIds") ? body.get("menuIds") : body.get("ids");
        if (raw instanceof List<?> list) {
            for (Object item : list) {
                if (item == null) {
                    continue;
                }
                if (item instanceof Number number) {
                    ids.add(number.longValue());
                } else {
                    String text = String.valueOf(item).trim();
                    if (!text.isEmpty()) {
                        try {
                            ids.add(Long.valueOf(text));
                        } catch (NumberFormatException ignored) {
                            // 非法ID忽略
                        }
                    }
                }
            }
        }
        return ids;
    }
}
