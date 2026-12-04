package com.wms.security;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wms.security.mapper.TokenBlacklistMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDateTime;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** Token 黑名单：退出即失效，内存缓存避免每请求查库。 */
@Slf4j
@Service
@RequiredArgsConstructor
public class TokenBlacklistService {

    private final TokenBlacklistMapper mapper;

    /** tokenHash -> 过期时间(epoch millis) */
    private final Map<String, Long> cache = new ConcurrentHashMap<>();

    public static String sha256(String token) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(token.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(64);
            for (byte b : digest) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (Exception e) {
            throw new IllegalStateException("SHA-256 不可用", e);
        }
    }

    public void blacklist(String token, LocalDateTime expireTime, Long userId, String username) {
        String hash = sha256(token);
        TokenBlacklist row = new TokenBlacklist();
        row.setTokenHash(hash);
        row.setUserId(userId);
        row.setUsername(username);
        row.setExpireTime(expireTime == null ? LocalDateTime.now().plusHours(2) : expireTime);
        row.setCreateTime(LocalDateTime.now());
        try {
            mapper.insert(row);
        } catch (Exception e) {
            // 重复退出：忽略唯一键冲突
            log.debug("token 已在黑名单: {}", e.getMessage());
        }
        cache.put(hash, row.getExpireTime().atZone(java.time.ZoneId.systemDefault()).toInstant().toEpochMilli());
    }

    public boolean isBlacklisted(String token) {
        String hash = sha256(token);
        Long exp = cache.get(hash);
        long now = System.currentTimeMillis();
        if (exp != null) {
            if (exp > now) {
                return true;
            }
            cache.remove(hash);
            return false;
        }
        Long count = mapper.selectCount(Wrappers.<TokenBlacklist>lambdaQuery()
                .eq(TokenBlacklist::getTokenHash, hash)
                .gt(TokenBlacklist::getExpireTime, LocalDateTime.now()));
        boolean black = count != null && count > 0;
        if (black) {
            cache.put(hash, now + 60_000L);
        }
        return black;
    }

    /** 每天凌晨清理过期记录。 */
    @Scheduled(cron = "0 30 3 * * ?")
    public void cleanup() {
        int deleted = mapper.delete(Wrappers.<TokenBlacklist>lambdaQuery()
                .lt(TokenBlacklist::getExpireTime, LocalDateTime.now().minusDays(1)));
        cache.entrySet().removeIf(e -> e.getValue() < System.currentTimeMillis());
        log.info("清理过期 Token 黑名单 {} 条", deleted);
    }
}
