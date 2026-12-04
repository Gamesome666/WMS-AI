package com.wms.security;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import jakarta.annotation.PostConstruct;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Date;

/** JWT 签发与解析（HS256）。 */
@Slf4j
@Component
public class JwtUtil {

    @Value("${wms.jwt.secret}")
    private String secret;

    @Value("${wms.jwt.expire-seconds:7200}")
    private long expireSeconds;

    private SecretKey key;

    @PostConstruct
    public void init() {
        byte[] bytes = secret.getBytes(StandardCharsets.UTF_8);
        if (bytes.length < 32) {
            throw new IllegalStateException("wms.jwt.secret 长度至少 32 字节");
        }
        this.key = Keys.hmacShaKeyFor(bytes);
    }

    /** 签发 Token。 */
    public String createToken(Long userId, String username) {
        Date now = new Date();
        Date exp = new Date(now.getTime() + expireSeconds * 1000L);
        return Jwts.builder()
                .subject(username)
                .claim("uid", userId)
                .claim("name", username)
                .issuedAt(now)
                .expiration(exp)
                .signWith(key)
                .compact();
    }

    /** 解析并校验；失败抛异常。 */
    public Claims parse(String token) {
        return Jwts.parser()
                .verifyWith(key)
                .build()
                .parseSignedClaims(token)
                .getPayload();
    }

    public String getUsername(String token) {
        return parse(token).getSubject();
    }

    public Long getUserId(String token) {
        Object uid = parse(token).get("uid");
        if (uid == null) {
            return null;
        }
        return Long.valueOf(String.valueOf(uid));
    }

    public Date getExpiration(String token) {
        return parse(token).getExpiration();
    }

    public long getExpireSeconds() {
        return expireSeconds;
    }
}
