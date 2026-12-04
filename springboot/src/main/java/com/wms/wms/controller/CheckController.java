package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.CheckDetailForm;
import com.wms.wms.dto.CheckForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.service.CheckService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/** 库存盘点 /api/wms/check */
@RestController
@RequestMapping("/api/wms/check")
@RequiredArgsConstructor
public class CheckController {

    private final CheckService checkService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(OrderQuery q) {
        return Result.ok(checkService.page(q));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(checkService.detail(id));
    }

    @PostMapping
    public Result<Map<String, Object>> create(@RequestBody CheckForm form) {
        return Result.ok(checkService.create(form));
    }

    /** 批量保存实盘数与差异 */
    @PostMapping("/{id}/detail")
    public Result<Void> saveDetails(@PathVariable Long id, @RequestBody List<CheckDetailForm> details) {
        checkService.saveDetails(id, details);
        return Result.ok();
    }

    /** 完成盘点：按差异写入库存与流水 */
    @PostMapping("/{id}/finish")
    public Result<Void> finish(@PathVariable Long id) {
        checkService.finish(id);
        return Result.ok();
    }

    @PostMapping("/{id}/void")
    public Result<Void> voidOrder(@PathVariable Long id) {
        checkService.voidOrder(id);
        return Result.ok();
    }
}
