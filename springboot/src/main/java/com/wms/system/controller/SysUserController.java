package com.wms.system.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.system.dto.ResetPasswordRequest;
import com.wms.system.dto.UserQuery;
import com.wms.system.dto.UserSaveRequest;
import com.wms.system.service.SysUserService;
import com.wms.system.vo.UserVO;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/** 用户管理 /api/system/user。 */
@RestController
@RequestMapping("/api/system/user")
@RequiredArgsConstructor
public class SysUserController {

    private final SysUserService userService;

    @GetMapping("/page")
    public Result<PageResult<UserVO>> page(UserQuery query) {
        return Result.ok(userService.page(query));
    }

    /** 详情：{user:{...}, roleIds:[...]} */
    @GetMapping("/{userId}")
    public Result<Map<String, Object>> detail(@PathVariable("userId") Long userId) {
        return Result.ok(userService.detail(userId));
    }

    @PostMapping
    public Result<Long> create(@RequestBody @Valid UserSaveRequest request) {
        return Result.ok("新增成功", userService.create(request));
    }

    @PutMapping
    public Result<Void> update(@RequestBody @Valid UserSaveRequest request) {
        userService.update(request);
        return Result.ok("修改成功", null);
    }

    @DeleteMapping("/{userId}")
    public Result<Void> delete(@PathVariable("userId") Long userId) {
        userService.delete(userId);
        return Result.ok("删除成功", null);
    }

    @PutMapping("/{userId}/status")
    public Result<Void> changeStatus(@PathVariable("userId") Long userId, @RequestParam("status") Integer status) {
        userService.changeStatus(userId, status);
        return Result.ok("状态已更新", null);
    }

    @PutMapping("/{userId}/resetPassword")
    public Result<Void> resetPassword(@PathVariable("userId") Long userId,
                                      @RequestBody @Valid ResetPasswordRequest request) {
        userService.resetPassword(userId, request);
        return Result.ok("密码已重置", null);
    }
}
