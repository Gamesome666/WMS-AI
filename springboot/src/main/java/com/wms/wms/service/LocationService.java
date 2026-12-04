package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.Stock;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.List;
import java.util.Map;

/** 库位服务。 */
@Service
@RequiredArgsConstructor
public class LocationService {

    private final LocationMapper locationMapper;
    private final StockMapper stockMapper;

    public PageResult<Map<String, Object>> page(MasterQuery q) {
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = locationMapper.pageWithNames(page, q);
        return Pages.of(result);
    }

    public List<Location> list(Long warehouseId, Long areaId) {
        return locationMapper.selectList(Wrappers.<Location>lambdaQuery()
                .eq(warehouseId != null, Location::getWarehouseId, warehouseId)
                .eq(areaId != null, Location::getAreaId, areaId)
                .orderByAsc(Location::getLocationCode));
    }

    /** 单据明细选库位：[{id, code, label}] */
    public List<Map<String, Object>> options(Long warehouseId) {
        return locationMapper.selectOptions(warehouseId);
    }

    public Location getById(Long id) {
        Location location = locationMapper.selectById(id);
        if (location == null) {
            throw BizException.of("库位不存在");
        }
        return location;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Location location) {
        checkRequired(location);
        location.setId(null);
        if (location.getStatus() == null) {
            location.setStatus(1);
        }
        if (!StringUtils.hasText(location.getLocationType())) {
            location.setLocationType("shelf");
        }
        location.setDelFlag(0);
        locationMapper.insert(location);
        return location.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Location location) {
        if (location.getId() == null) {
            throw BizException.of("库位ID不能为空");
        }
        getById(location.getId());
        checkRequired(location);
        location.setDelFlag(null);
        locationMapper.updateById(location);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Location location = getById(id);
        Long stockCount = stockMapper.selectCount(Wrappers.<Stock>lambdaQuery()
                .eq(Stock::getLocationId, id));
        if (stockCount != null && stockCount > 0) {
            throw BizException.of("库位[%s]上还有 %d 条库存记录，无法删除", location.getLocationCode(), stockCount);
        }
        locationMapper.deleteById(id);
    }

    private void checkRequired(Location location) {
        if (location.getWarehouseId() == null) {
            throw BizException.of("所属仓库不能为空");
        }
        if (location.getAreaId() == null) {
            throw BizException.of("所属库区不能为空");
        }
        if (!StringUtils.hasText(location.getLocationCode())) {
            throw BizException.of("库位编码不能为空");
        }
        if (!StringUtils.hasText(location.getLocationName())) {
            throw BizException.of("库位名称不能为空");
        }
    }
}
