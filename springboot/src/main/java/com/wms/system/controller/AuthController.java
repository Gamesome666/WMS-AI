package com.wms.system.controller;

import com.wms.common.Result;
import com.wms.system.dto.LoginRequest;
import com.wms.system.dto.PasswordChangeRequest;
import com.wms.system.service.AuthService;
import com.wms.system.vo.LoginVO;
import com.wms.system.vo.RouteVO;
import com.wms.system.vo.UserInfoVO;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/** 认证接口 /api/auth。 */
@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;

    /** 登录（唯一免鉴权接口）。 */
    @PostMapping("/login")
    public Result<LoginVO> login(@RequestBody @Valid LoginRequest request, HttpServletRequest httpRequest) {
        return Result.ok("登录成功", authService.login(request, httpRequest));
    }

    /** 当前用户信息 + 角色 + 权限。 */
    @GetMapping("/info")
    public Result<UserInfoVO> info() {
        return Result.ok(authService.info());
    }

    /** 当前用户可见的动态路由树。 */
    @GetMapping("/menus")
    public Result<List<RouteVO>> menus() {
        return Result.ok(authService.menus());
    }

    /** 退出登录：Token 拉黑。 */
    @PostMapping("/logout")
    public Result<Void> logout(HttpServletRequest request,
                               @RequestHeader(value = "Authorization", required = false) String authorization) {
        String header = authorization != null ? authorization : request.getHeader("Authorization");
        authService.logout(header);
        return Result.ok("退出成功", null);
    }

    /** 修改本人密码。 */
    @PutMapping("/password")
    public Result<Void> changePassword(@RequestBody @Valid PasswordChangeRequest request) {
        authService.changePassword(request);
        return Result.ok("密码修改成功", null);
    }
}
