package com.wms.system.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wms.common.BizException;
import com.wms.security.JwtUtil;
import com.wms.security.TokenBlacklistService;
import com.wms.security.UserContext;
import com.wms.system.dto.LoginRequest;
import com.wms.system.dto.PasswordChangeRequest;
import com.wms.system.entity.LoginLog;
import com.wms.system.entity.SysMenu;
import com.wms.system.entity.SysRole;
import com.wms.system.entity.SysUser;
import com.wms.system.mapper.LoginLogMapper;
import com.wms.system.mapper.SysMenuMapper;
import com.wms.system.mapper.SysRoleMapper;
import com.wms.system.mapper.SysUserMapper;
import com.wms.system.vo.LoginVO;
import com.wms.system.vo.MetaVO;
import com.wms.system.vo.RouteVO;
import com.wms.system.vo.UserInfoVO;
import com.wms.system.vo.UserVO;
import jakarta.servlet.http.HttpServletRequest;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Date;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 认证服务：登录、当前用户信息、动态路由、退出、修改本人密码。
 * <p>登录失败也必须落 sys_login_log，因此该方法刻意不加事务（避免抛异常时回滚日志）。</p>
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class AuthService {

    private static final String ADMIN_ROLE_KEY = "admin";
    private static final int MAX_TREE_DEPTH = 10;

    private final SysUserMapper userMapper;
    private final SysRoleMapper roleMapper;
    private final SysMenuMapper menuMapper;
    private final LoginLogMapper loginLogMapper;
    private final JwtUtil jwtUtil;
    private final TokenBlacklistService blacklistService;
    private final PasswordEncoder passwordEncoder;

    // ------------------------------------------------------------------ 登录

    public LoginVO login(LoginRequest request, HttpServletRequest httpRequest) {
        String username = request.getUsername() == null ? "" : request.getUsername().trim();
        String password = request.getPassword() == null ? "" : request.getPassword();
        String ip = clientIp(httpRequest);
        String ua = clientUa(httpRequest);

        SysUser user = userMapper.selectOne(Wrappers.<SysUser>lambdaQuery()
                .eq(SysUser::getUsername, username)
                .last("LIMIT 1"));

        if (user == null) {
            writeLoginLog(username, ip, ua, 0, "账号不存在");
            throw BizException.of("用户名或密码错误");
        }
        if (!passwordEncoder.matches(password, user.getPassword())) {
            writeLoginLog(username, ip, ua, 0, "密码错误");
            throw BizException.of("用户名或密码错误");
        }
        if (user.getStatus() != null && user.getStatus() == 0) {
            writeLoginLog(username, ip, ua, 0, "账号已停用");
            throw BizException.of("账号已停用，请联系管理员");
        }

        String token = jwtUtil.createToken(user.getUserId(), user.getUsername());

        SysUser touch = new SysUser();
        touch.setUserId(user.getUserId());
        touch.setLoginIp(ip);
        touch.setLoginDate(LocalDateTime.now());
        userMapper.updateById(touch);

        writeLoginLog(username, ip, ua, 1, "登录成功");

        LoginVO.LoginUserVO info = new LoginVO.LoginUserVO();
        info.setUserId(user.getUserId());
        info.setUsername(user.getUsername());
        info.setNickname(user.getNickname());
        info.setAvatar(user.getAvatar());

        LoginVO vo = new LoginVO();
        vo.setToken(token);
        vo.setTokenType("Bearer");
        vo.setExpiresIn(jwtUtil.getExpireSeconds());
        vo.setUser(info);
        return vo;
    }

    // -------------------------------------------------------------- 当前用户

    public UserInfoVO info() {
        Long userId = UserContext.userId();
        SysUser user = userMapper.selectById(userId);
        if (user == null) {
            throw BizException.of("用户不存在或已被删除");
        }

        List<SysRole> roleList = roleMapper.selectByUserId(userId);
        List<String> roleKeys = new ArrayList<>();
        List<String> roleNames = new ArrayList<>();
        List<Long> roleIds = new ArrayList<>();
        for (SysRole role : roleList) {
            if (role.getRoleKey() != null) {
                roleKeys.add(role.getRoleKey());
            }
            if (role.getRoleName() != null) {
                roleNames.add(role.getRoleName());
            }
            roleIds.add(role.getRoleId());
        }

        List<String> perms = roleKeys.contains(ADMIN_ROLE_KEY)
                ? menuMapper.selectAllPerms()
                : menuMapper.selectPermsByUserId(userId);

        UserVO userVO = new UserVO();
        userVO.setUserId(user.getUserId());
        userVO.setUsername(user.getUsername());
        userVO.setNickname(user.getNickname());
        userVO.setDeptName(user.getDeptName());
        userVO.setEmail(user.getEmail());
        userVO.setPhone(user.getPhone());
        userVO.setSex(user.getSex());
        userVO.setAvatar(user.getAvatar());
        userVO.setStatus(user.getStatus());
        userVO.setLoginIp(user.getLoginIp());
        userVO.setLoginDate(user.getLoginDate());
        userVO.setRemark(user.getRemark());
        userVO.setCreateTime(user.getCreateTime());
        userVO.setRoleIds(roleIds);
        userVO.setRoleNames(roleNames);

        UserInfoVO vo = new UserInfoVO();
        vo.setUser(userVO);
        vo.setRoles(dedup(roleKeys));
        vo.setPermissions(dedup(perms));
        return vo;
    }

    // -------------------------------------------------------------- 动态路由

    public List<RouteVO> menus() {
        Long userId = UserContext.userId();
        List<SysMenu> flat = isAdmin(userId)
                ? menuMapper.selectAllRouterMenus()
                : menuMapper.selectRouterMenusByUserId(userId);
        return buildRoutes(flat);
    }

    /** 菜单列表 → 前端路由树（parent_id 建树、order_num 升序、name 全局唯一）。 */
    private List<RouteVO> buildRoutes(List<SysMenu> flat) {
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

        Set<String> usedNames = new HashSet<>();
        List<RouteVO> result = new ArrayList<>();
        for (SysMenu root : roots) {
            result.add(toRoute(root, null, childrenOf, usedNames, 0));
        }
        return result;
    }

    private RouteVO toRoute(SysMenu menu, String parentName, Map<Long, List<SysMenu>> childrenOf,
                            Set<String> usedNames, int depth) {
        String baseName = camel(menu.getPath(), menu.getMenuName());
        String rawName = parentName == null || parentName.isEmpty() ? baseName : parentName + baseName;

        RouteVO vo = new RouteVO();
        vo.setName(uniqueName(rawName, usedNames));
        vo.setPath(menu.getPath() == null ? "" : menu.getPath());
        vo.setComponent(menu.getComponent());
        if (hasText(menu.getRedirect())) {
            vo.setRedirect(menu.getRedirect());
        }

        MetaVO meta = new MetaVO();
        meta.setTitle(menu.getMenuName());
        if (hasText(menu.getIcon()) && !"#".equals(menu.getIcon().trim())) {
            meta.setIcon(menu.getIcon());
        }
        meta.setHidden(menu.getVisible() != null && menu.getVisible() == 0);
        if (hasText(menu.getPerms())) {
            meta.setPermission(menu.getPerms());
        }
        vo.setMeta(meta);

        if (depth < MAX_TREE_DEPTH) {
            List<SysMenu> kids = childrenOf.get(menu.getMenuId());
            if (kids != null && !kids.isEmpty()) {
                List<RouteVO> children = new ArrayList<>();
                for (SysMenu kid : kids) {
                    children.add(toRoute(kid, vo.getName(), childrenOf, usedNames, depth + 1));
                }
                vo.setChildren(children);
            }
        }
        return vo;
    }

    /**
     * path 段 → 大驼峰："/system" → "System"，"user" → "User"，"stock/flow" → "StockFlow"。
     * path 为空时退化为菜单名。
     */
    private String camel(String path, String fallback) {
        String source = hasText(path) ? path : fallback;
        if (!hasText(source)) {
            return "Menu";
        }
        StringBuilder sb = new StringBuilder();
        for (String part : source.trim().split("[^A-Za-z0-9]+")) {
            if (part.isEmpty()) {
                continue;
            }
            sb.append(Character.toUpperCase(part.charAt(0)));
            if (part.length() > 1) {
                sb.append(part.substring(1));
            }
        }
        if (sb.length() == 0) {
            // 纯中文等无 ASCII 字母的路径，退化为菜单名，最后兜底
            if (hasText(fallback)) {
                String stripped = fallback.replaceAll("[^A-Za-z0-9]", "");
                return stripped.isEmpty() ? "Menu" : stripped;
            }
            return "Menu";
        }
        return sb.toString();
    }

    /** 全局唯一路由名，冲突时追加序号。 */
    private String uniqueName(String name, Set<String> usedNames) {
        if (usedNames.add(name)) {
            return name;
        }
        int index = 2;
        while (!usedNames.add(name + index)) {
            index++;
        }
        return name + index;
    }

    // ------------------------------------------------------------------ 退出

    public void logout(String authorizationHeader) {
        String token = stripToken(authorizationHeader);
        if (!hasText(token)) {
            throw BizException.of("缺少登录凭证");
        }
        LocalDateTime expireTime = null;
        try {
            Date exp = jwtUtil.getExpiration(token);
            if (exp != null) {
                expireTime = LocalDateTime.ofInstant(exp.toInstant(), ZoneId.systemDefault());
            }
        } catch (Exception e) {
            log.debug("退出时解析 token 失败，按默认有效期拉黑: {}", e.getMessage());
        }
        Long userId = null;
        String username = null;
        try {
            userId = jwtUtil.getUserId(token);
            username = jwtUtil.getUsername(token);
        } catch (Exception ignored) {
            // 已过期 token 也要能退出
        }
        blacklistService.blacklist(token, expireTime, userId, username);
    }

    // ------------------------------------------------------------ 修改密码

    public void changePassword(PasswordChangeRequest request) {
        Long userId = UserContext.userId();
        SysUser user = userMapper.selectById(userId);
        if (user == null) {
            throw BizException.of("用户不存在或已被删除");
        }
        if (!passwordEncoder.matches(request.getOldPassword(), user.getPassword())) {
            throw BizException.of("原密码错误");
        }
        if (request.getOldPassword().equals(request.getNewPassword())) {
            throw BizException.of("新密码不能与原密码相同");
        }
        SysUser update = new SysUser();
        update.setUserId(userId);
        update.setPassword(passwordEncoder.encode(request.getNewPassword()));
        userMapper.updateById(update);
    }

    // ------------------------------------------------------------------ 工具

    /** 是否拥有 admin 角色。 */
    public boolean isAdmin(Long userId) {
        List<String> keys = roleMapper.selectRoleKeysByUserId(userId);
        return keys != null && keys.contains(ADMIN_ROLE_KEY);
    }

    private void writeLoginLog(String username, String ip, String userAgent, int status, String msg) {
        try {
            LoginLog row = new LoginLog();
            row.setUsername(username);
            row.setIp(ip);
            row.setUserAgent(userAgent);
            row.setStatus(status);
            row.setMsg(msg);
            row.setCreateTime(LocalDateTime.now());
            loginLogMapper.insert(row);
        } catch (Exception e) {
            log.warn("写登录日志失败: {}", e.getMessage());
        }
    }

    /** 客户端 IP：优先代理头，兼容 IPv6 与端口。 */
    public static String clientIp(HttpServletRequest request) {
        if (request == null) {
            return null;
        }
        String[] headers = {"X-Forwarded-For", "X-Real-IP", "Proxy-Client-IP", "WL-Proxy-Client-IP"};
        for (String header : headers) {
            String value = request.getHeader(header);
            if (hasText(value) && !"unknown".equalsIgnoreCase(value.trim())) {
                String first = value.split(",")[0].trim();
                return truncate(first, 64);
            }
        }
        return truncate(request.getRemoteAddr(), 64);
    }

    private static String clientUa(HttpServletRequest request) {
        if (request == null) {
            return null;
        }
        return truncate(request.getHeader("User-Agent"), 500);
    }

    public static String stripToken(String authorizationHeader) {
        if (!hasText(authorizationHeader)) {
            return null;
        }
        String value = authorizationHeader.trim();
        if (value.regionMatches(true, 0, "Bearer ", 0, 7)) {
            return value.substring(7).trim();
        }
        return value;
    }

    private static String truncate(String value, int max) {
        if (value == null) {
            return null;
        }
        return value.length() <= max ? value : value.substring(0, max);
    }

    private static List<String> dedup(List<String> source) {
        Set<String> set = new LinkedHashSet<>();
        if (source != null) {
            for (String item : source) {
                if (item == null) {
                    continue;
                }
                String value = item.trim();
                if (value.isEmpty()) {
                    continue;
                }
                set.add(value);
            }
        }
        return new ArrayList<>(set);
    }

    public static boolean hasText(String value) {
        return value != null && !value.trim().isEmpty();
    }
}
