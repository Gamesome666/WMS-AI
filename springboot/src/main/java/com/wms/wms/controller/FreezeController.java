package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.FreezeForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.service.FreezeService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/** 冻结/解冻 /api/wms/freeze */
@RestController
@RequestMapping("/api/wms/freeze")
@RequiredArgsConstructor
public class FreezeController {

    private final FreezeService freezeService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(OrderQuery q) {
        return Result.ok(freezeService.page(q));
    }

    @PostMapping
    public Result<Map<String, Object>> create(@RequestBody FreezeForm form) {
        return Result.ok(freezeService.create(form));
    }

    @PostMapping("/{id}/unfreeze")
    public Result<Void> unfreeze(@PathVariable Long id) {
        freezeService.unfreeze(id);
        return Result.ok();
    }
}
