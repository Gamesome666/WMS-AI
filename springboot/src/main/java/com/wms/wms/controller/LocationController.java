package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Location;
import com.wms.wms.service.LocationService;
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

/** 库位 /api/wms/location */
@RestController
@RequestMapping("/api/wms/location")
@RequiredArgsConstructor
public class LocationController {

    private final LocationService locationService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(MasterQuery q) {
        return Result.ok(locationService.page(q));
    }

    @GetMapping("/list")
    public Result<List<Location>> list(@RequestParam(required = false) Long warehouseId,
                                       @RequestParam(required = false) Long areaId) {
        return Result.ok(locationService.list(warehouseId, areaId));
    }

    /** 单据明细选库位：[{id, code, label}] */
    @GetMapping("/options")
    public Result<List<Map<String, Object>>> options(@RequestParam(required = false) Long warehouseId) {
        return Result.ok(locationService.options(warehouseId));
    }

    @GetMapping("/{id}")
    public Result<Location> detail(@PathVariable Long id) {
        return Result.ok(locationService.getById(id));
    }

    @PostMapping
    public Result<Long> create(@RequestBody Location location) {
        return Result.ok(locationService.create(location));
    }

    @PutMapping
    public Result<Void> update(@RequestBody Location location) {
        locationService.update(location);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        locationService.delete(id);
        return Result.ok();
    }
}
