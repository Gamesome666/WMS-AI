package com.wms.wms.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.wms.common.Result;
import com.wms.wms.entity.AgentConfig;
import com.wms.wms.mapper.AgentConfigMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.time.LocalDateTime;
import java.util.List;

/**
 * Agent / subagent 编排 /api/wms/ai/agent-config
 *
 * 关掉某位专家后，Python 侧构造工具表时会跳过它，主管也就不再分派；
 * 改了 system_prompt 会覆盖代码内置 prompt（留空则用内置）。
 */
@RestController
@RequestMapping("/api/wms/ai/agent-config")
@RequiredArgsConstructor
public class AgentConfigController {

    private final AgentConfigMapper mapper;

    @GetMapping("/list")
    public Result<List<AgentConfig>> list() {
        return Result.ok(mapper.selectList(
                new LambdaQueryWrapper<AgentConfig>()
                        .orderByAsc(AgentConfig::getDispatchOrder)
                        .orderByAsc(AgentConfig::getId)));
    }

    @PutMapping
    public Result<Void> update(@RequestBody AgentConfig body) {
        if (body.getId() == null) {
            return Result.fail("缺少 id");
        }
        // 只允许改这几个字段，key/role/tools 由系统维护
        AgentConfig patch = new AgentConfig();
        patch.setId(body.getId());
        patch.setAgentLabel(body.getAgentLabel());
        patch.setEnabled(body.getEnabled());
        patch.setModelOverride(body.getModelOverride());
        patch.setTemperature(body.getTemperature());
        patch.setMaxRounds(body.getMaxRounds());
        patch.setSystemPrompt(body.getSystemPrompt());
        patch.setDispatchHint(body.getDispatchHint());
        patch.setDispatchOrder(body.getDispatchOrder());
        patch.setRemark(body.getRemark());
        patch.setUpdateTime(LocalDateTime.now());
        mapper.updateById(patch);
        return Result.ok();
    }

    @PostMapping("/{agentKey}/toggle")
    public Result<Void> toggle(@PathVariable String agentKey,
                               @RequestParam(defaultValue = "1") Integer enabled) {
        int n = mapper.update(null, new LambdaUpdateWrapper<AgentConfig>()
                .eq(AgentConfig::getAgentKey, agentKey)
                .set(AgentConfig::getEnabled, enabled)
                .set(AgentConfig::getUpdateTime, LocalDateTime.now()));
        return n > 0 ? Result.ok() : Result.fail("未找到 " + agentKey);
    }

    /** 恢复默认：清掉所有覆盖项（prompt/模型/温度），轮次与启用状态复位 */
    @PostMapping("/reset/{agentKey}")
    public Result<Void> reset(@PathVariable String agentKey) {
        int n = mapper.update(null, new LambdaUpdateWrapper<AgentConfig>()
                .eq(AgentConfig::getAgentKey, agentKey)
                .set(AgentConfig::getSystemPrompt, null)
                .set(AgentConfig::getModelOverride, "")
                .set(AgentConfig::getTemperature, null)
                .set(AgentConfig::getMaxRounds, 2)
                .set(AgentConfig::getEnabled, 1)
                .set(AgentConfig::getUpdateTime, LocalDateTime.now()));
        return n > 0 ? Result.ok() : Result.fail("未找到 " + agentKey);
    }
}
