package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Area;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.Stock;
import com.wms.wms.mapper.AreaMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.List;
import java.util.Map;

/** 库区服务。 */
@Service
@RequiredArgsConstructor
public class AreaService {

    private final AreaMapper areaMapper;
    private final LocationMapper locationMapper;
    private final StockMapper stockMapper;

    public PageResult<Map<String, Object>> page(MasterQuery q) {
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = areaMapper.pageWithWarehouse(page, q);
        return Pages.of(result);
    }

    public List<Area> list(Long warehouseId) {
        return areaMapper.selectList(Wrappers.<Area>lambdaQuery()
                .eq(warehouseId != null, Area::getWarehouseId, warehouseId)
                .orderByAsc(Area::getAreaCode));
    }

    public Area getById(Long id) {
        Area area = areaMapper.selectById(id);
        if (area == null) {
            throw BizException.of("库区不存在");
        }
        return area;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Area area) {
        checkRequired(area);
        area.setId(null);
        if (area.getStatus() == null) {
            area.setStatus(1);
        }
        if (!StringUtils.hasText(area.getAreaType())) {
            area.setAreaType("normal");
        }
        area.setDelFlag(0);
        areaMapper.insert(area);
        return area.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Area area) {
        if (area.getId() == null) {
            throw BizException.of("库区ID不能为空");
        }
        getById(area.getId());
        checkRequired(area);
        area.setDelFlag(null);
        areaMapper.updateById(area);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Area area = getById(id);
        Long locCount = locationMapper.selectCount(Wrappers.<Location>lambdaQuery()
                .eq(Location::getAreaId, id));
        if (locCount != null && locCount > 0) {
            throw BizException.of("库区[%s]下还有 %d 个库位，请先删除库位", area.getAreaName(), locCount);
        }
        Long stockCount = stockMapper.selectCount(Wrappers.<Stock>lambdaQuery()
                .eq(Stock::getAreaId, id));
        if (stockCount != null && stockCount > 0) {
            throw BizException.of("库区[%s]下还有库存记录，无法删除", area.getAreaName());
        }
        areaMapper.deleteById(id);
    }

    private void checkRequired(Area area) {
        if (area.getWarehouseId() == null) {
            throw BizException.of("所属仓库不能为空");
        }
        if (!StringUtils.hasText(area.getAreaCode())) {
            throw BizException.of("库区编码不能为空");
        }
        if (!StringUtils.hasText(area.getAreaName())) {
            throw BizException.of("库区名称不能为空");
        }
    }
}
