package com.wms.system.controller;

import com.wms.common.Result;
import com.wms.system.dto.MenuSaveRequest;
import com.wms.system.service.SysMenuService;
import com.wms.system.vo.MenuVO;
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

import java.util.List;

/** 菜单管理 /api/system/menu。 */
@RestController
@RequestMapping("/api/system/menu")
@RequiredArgsConstructor
public class SysMenuController {

    private final SysMenuService menuService;

    /** 全量菜单树。 */
    @GetMapping("/tree")
    public Result<List<MenuVO>> tree() {
        return Result.ok(menuService.tree());
    }

    @GetMapping("/{menuId}")
    public Result<MenuVO> detail(@PathVariable("menuId") Long menuId) {
        return Result.ok(menuService.detail(menuId));
    }

    @PostMapping
    public Result<Long> create(@RequestBody @Valid MenuSaveRequest request) {
        return Result.ok("新增成功", menuService.create(request));
    }

    @PutMapping
    public Result<Void> update(@RequestBody @Valid MenuSaveRequest request) {
        menuService.update(request);
        return Result.ok("修改成功", null);
    }

    @DeleteMapping("/{menuId}")
    public Result<Void> delete(@PathVariable("menuId") Long menuId) {
        menuService.delete(menuId);
        return Result.ok("删除成功", null);
    }
}
