package com.wms.wms.controller;

import com.wms.common.Result;
import com.wms.wms.mapper.AiSettingMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/**
 * AI 全局设置 /api/wms/ai/setting
 *
 * rag_enabled / rag_top_k / rag_min_score / chat_history_limit / expert_parallel …
 * Python 侧 3 秒 TTL 缓存，保存后自动生效。
 */
@RestController
@RequestMapping("/api/wms/ai/setting")
@RequiredArgsConstructor
public class AiSettingController {

    private final AiSettingMapper mapper;

    @GetMapping("/list")
    public Result<List<Map<String, Object>>> list() {
        return Result.ok(mapper.list());
    }

    /** 批量 upsert：只更新 setting_value，不新增未知键的默认说明 */
    @PutMapping("/batch")
    public Result<Integer> batch(@RequestBody List<Map<String, Object>> items) {
        int n = 0;
        if (items == null) {
            return Result.ok(0);
        }
        for (Map<String, Object> item : items) {
            Object key = item.get("settingKey");
            if (key == null || String.valueOf(key).isBlank()) {
                continue;
            }
            Object value = item.get("settingValue");
            Object type = item.getOrDefault("valueType", "string");
            Object remark = item.get("remark");
            n += mapper.upsert(String.valueOf(key),
                    value == null ? "" : String.valueOf(value),
                    String.valueOf(type),
                    remark == null ? null : String.valueOf(remark));
        }
        return Result.ok(n);
    }
}
