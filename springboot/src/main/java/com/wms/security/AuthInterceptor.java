package com.wms.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.wms.common.Result;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

import java.nio.charset.StandardCharsets;

/** JWT 鉴权拦截器：校验签名、过期、黑名单，并把登录用户放入 ThreadLocal。 */
@Slf4j
@Component
@RequiredArgsConstructor
public class AuthInterceptor implements HandlerInterceptor {

    private final JwtUtil jwtUtil;
    private final TokenBlacklistService blacklistService;
    private final ObjectMapper objectMapper;

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler)
            throws Exception {
        if ("OPTIONS".equalsIgnoreCase(request.getMethod())) {
            return true;
        }
        String header = request.getHeader("Authorization");
        if (header == null || header.isBlank()) {
            return reject(response, "缺少登录凭证，请先登录");
        }
        String token = header.startsWith("Bearer ") ? header.substring(7).trim() : header.trim();
        if (token.isEmpty()) {
            return reject(response, "登录凭证为空");
        }
        try {
            Claims claims = jwtUtil.parse(token);
            if (blacklistService.isBlacklisted(token)) {
                return reject(response, "登录已退出，请重新登录");
            }
            LoginUser user = new LoginUser();
            Object uid = claims.get("uid");
            user.setUserId(uid == null ? null : Long.valueOf(String.valueOf(uid)));
            user.setUsername(claims.getSubject());
            UserContext.set(user);
            return true;
        } catch (JwtException | IllegalArgumentException e) {
            return reject(response, "登录已过期或凭证无效，请重新登录");
        }
    }

    @Override
    public void afterCompletion(HttpServletRequest request, HttpServletResponse response,
                               Object handler, Exception ex) {
        UserContext.clear();
    }

    private boolean reject(HttpServletResponse response, String msg) throws Exception {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.getWriter().write(objectMapper.writeValueAsString(Result.fail(401, msg)));
        return false;
    }
}
