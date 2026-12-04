package com.wms.wms.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.wms.common.Result;
import com.wms.wms.entity.LlmConfig;
import com.wms.wms.mapper.LlmConfigMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 大模型配置 /api/wms/ai/llm-config
 *
 * 管理员在这里维护多套网关配置，只有 is_default=1 的那条生效；
 * Python 侧每 3 秒读一次库，所以保存后无需重启服务。
 */
@RestController
@RequestMapping("/api/wms/ai/llm-config")
@RequiredArgsConstructor
public class LlmConfigController {

    private final LlmConfigMapper mapper;

    @GetMapping("/list")
    public Result<List<LlmConfig>> list() {
        List<LlmConfig> rows = mapper.selectList(
                new LambdaQueryWrapper<LlmConfig>().orderByDesc(LlmConfig::getIsDefault).orderByAsc(LlmConfig::getId));
        rows.forEach(r -> r.setApiKey(mask(r.getApiKey())));
        return Result.ok(rows);
    }

    @PostMapping
    public Result<Long> create(@RequestBody LlmConfig body) {
        body.setId(null);
        body.setApiKey(unmask(body.getApiKey()));
        if (body.getIsDefault() == null) {
            body.setIsDefault(0);
        }
        if (body.getEnabled() == null) {
            body.setEnabled(1);
        }
        body.setCreateTime(LocalDateTime.now());
        body.setUpdateTime(LocalDateTime.now());
        mapper.insert(body);
        if (Integer.valueOf(1).equals(body.getIsDefault())) {
            activate(body.getId());
        }
        return Result.ok(body.getId());
    }

    @PutMapping
    public Result<Void> update(@RequestBody LlmConfig body) {
        if (body.getId() == null) {
            return Result.fail("缺少 id");
        }
        LlmConfig old = mapper.selectById(body.getId());
        if (old == null) {
            return Result.fail("配置不存在");
        }
        // 前端回传的是打码值时不覆盖真实 key
        if (body.getApiKey() == null || body.getApiKey().contains("****")) {
            body.setApiKey(old.getApiKey());
        }
        body.setUpdateTime(LocalDateTime.now());
        mapper.updateById(body);
        if (Integer.valueOf(1).equals(body.getIsDefault())) {
            activate(body.getId());
        }
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        LlmConfig old = mapper.selectById(id);
        if (old == null) {
            return Result.ok();
        }
        if (Integer.valueOf(1).equals(old.getIsDefault())) {
            return Result.fail("当前默认配置不能删除，请先切换默认配置");
        }
        mapper.deleteById(id);
        return Result.ok();
    }

    /** 设为默认：同一时刻只允许一条 is_default=1 */
    @PostMapping("/{id}/activate")
    public Result<Void> activateApi(@PathVariable Long id) {
        activate(id);
        return Result.ok();
    }

    private void activate(Long id) {
        mapper.update(null, new LambdaUpdateWrapper<LlmConfig>().set(LlmConfig::getIsDefault, 0));
        mapper.update(null, new LambdaUpdateWrapper<LlmConfig>()
                .eq(LlmConfig::getId, id)
                .set(LlmConfig::getIsDefault, 1)
                .set(LlmConfig::getEnabled, 1));
    }

    /** 连通性测试：真发一次 8 token 的 chat/completions */
    @PostMapping("/test")
    public Result<Map<String, Object>> test(@RequestBody Map<String, String> body) {
        String baseUrl = trimTrailingSlash(body.getOrDefault("baseUrl", ""));
        String apiKey = body.getOrDefault("apiKey", "");
        String model = body.getOrDefault("model", "");
        Map<String, Object> out = new HashMap<>();
        if (apiKey.contains("****")) {
            apiKey = unmask(apiKey);
        }
        if (baseUrl.isEmpty() || apiKey.isEmpty() || model.isEmpty()) {
            out.put("ok", false);
            out.put("latencyMs", 0);
            out.put("message", "baseUrl / apiKey / model 都不能为空");
            return Result.ok(out);
        }
        long started = System.currentTimeMillis();
        try {
            String payload = String.format(
                    "{\"model\":\"%s\",\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}],\"max_tokens\":8}",
                    model.replace("\"", ""));
            HttpRequest req = HttpRequest.newBuilder(URI.create(baseUrl + "/chat/completions"))
                    .timeout(Duration.ofSeconds(20))
                    .header("Content-Type", "application/json")
                    .header("Authorization", "Bearer " + apiKey)
                    .header("x-opencode-session", "wms-console")
                    .POST(HttpRequest.BodyPublishers.ofString(payload))
                    .build();
            HttpResponse<String> resp = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(10))
                    .build()
                    .send(req, HttpResponse.BodyHandlers.ofString());
            long cost = System.currentTimeMillis() - started;
            out.put("latencyMs", cost);
            out.put("ok", resp.statusCode() / 100 == 2);
            String snippet = resp.body() == null ? "" : resp.body();
            if (snippet.length() > 200) {
                snippet = snippet.substring(0, 200) + "…";
            }
            out.put("message", "HTTP " + resp.statusCode() + " " + snippet);
        } catch (Exception e) {
            out.put("ok", false);
            out.put("latencyMs", System.currentTimeMillis() - started);
            out.put("message", "请求失败：" + e.getMessage());
        }
        return Result.ok(out);
    }

    private static String trimTrailingSlash(String s) {
        if (s == null) {
            return "";
        }
        String t = s.trim();
        while (t.endsWith("/")) {
            t = t.substring(0, t.length() - 1);
        }
        return t;
    }

    /** oc_sk_1a2b…9z8y → 前 6 位 + **** + 后 4 位 */
    static String mask(String key) {
        if (key == null || key.isEmpty()) {
            return "";
        }
        if (key.length() <= 12) {
            return "****";
        }
        return key.substring(0, 6) + "****" + key.substring(key.length() - 4);
    }

    /** 打码值无法还原：这里返回空串由调用方回退到库里的旧值 */
    static String unmask(String key) {
        if (key == null || key.contains("****")) {
            return null;
        }
        return key;
    }
}
