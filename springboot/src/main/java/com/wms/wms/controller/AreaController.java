package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Area;
import com.wms.wms.service.AreaService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/** 库区 /api/wms/area */
@RestController
@RequestMapping("/api/wms/area")
@RequiredArgsConstructor
public class AreaController {

    private final AreaService areaService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(MasterQuery q) {
        return Result.ok(areaService.page(q));
    }

    @GetMapping("/list")
    public Result<List<Area>> list(@RequestParam(required = false) Long warehouseId) {
        return Result.ok(areaService.list(warehouseId));
    }

    @GetMapping("/{id}")
    public Result<Area> detail(@PathVariable Long id) {
        return Result.ok(areaService.getById(id));
    }

    @PostMapping
    public Result<Long> create(@RequestBody Area area) {
        return Result.ok(areaService.create(area));
    }

    @PutMapping
    public Result<Void> update(@RequestBody Area area) {
        areaService.update(area);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        areaService.delete(id);
        return Result.ok();
    }
}
