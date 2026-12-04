package com.wms.wms.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Area;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.Warehouse;
import com.wms.wms.mapper.AreaMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.WarehouseMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.List;

/** 仓库服务。 */
@Service
@RequiredArgsConstructor
public class WarehouseService {

    private final WarehouseMapper warehouseMapper;
    private final AreaMapper areaMapper;
    private final LocationMapper locationMapper;

    public PageResult<Warehouse> page(MasterQuery q) {
        Page<Warehouse> page = new Page<>(q.safePageNum(), q.safePageSize());
        String kw = q.getKeyword();
        return PageResult.of(warehouseMapper.selectPage(page, Wrappers.<Warehouse>lambdaQuery()
                .and(StringUtils.hasText(kw), w -> w
                        .like(Warehouse::getWarehouseCode, kw).or()
                        .like(Warehouse::getWarehouseName, kw))
                .eq(q.getStatus() != null, Warehouse::getStatus, q.getStatus())
                .orderByAsc(Warehouse::getId)));
    }

    public List<Warehouse> list() {
        return warehouseMapper.selectList(Wrappers.<Warehouse>lambdaQuery()
                .orderByAsc(Warehouse::getWarehouseCode));
    }

    public Warehouse getById(Long id) {
        Warehouse warehouse = warehouseMapper.selectById(id);
        if (warehouse == null) {
            throw BizException.of("仓库不存在");
        }
        return warehouse;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Warehouse warehouse) {
        checkRequired(warehouse);
        warehouse.setId(null);
        if (warehouse.getStatus() == null) {
            warehouse.setStatus(1);
        }
        warehouse.setDelFlag(0);
        warehouseMapper.insert(warehouse);
        return warehouse.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Warehouse warehouse) {
        if (warehouse.getId() == null) {
            throw BizException.of("仓库ID不能为空");
        }
        getById(warehouse.getId());
        checkRequired(warehouse);
        warehouse.setDelFlag(null);
        warehouseMapper.updateById(warehouse);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Warehouse warehouse = getById(id);
        Long areaCount = areaMapper.selectCount(Wrappers.<Area>lambdaQuery()
                .eq(Area::getWarehouseId, id));
        if (areaCount != null && areaCount > 0) {
            throw BizException.of("仓库[%s]下还有 %d 个库区，请先删除库区", warehouse.getWarehouseName(), areaCount);
        }
        Long locCount = locationMapper.selectCount(Wrappers.<Location>lambdaQuery()
                .eq(Location::getWarehouseId, id));
        if (locCount != null && locCount > 0) {
            throw BizException.of("仓库[%s]下还有 %d 个库位，请先删除库位", warehouse.getWarehouseName(), locCount);
        }
        warehouseMapper.deleteById(id);
    }

    private void checkRequired(Warehouse warehouse) {
        if (!StringUtils.hasText(warehouse.getWarehouseCode())) {
            throw BizException.of("仓库编码不能为空");
        }
        if (!StringUtils.hasText(warehouse.getWarehouseName())) {
            throw BizException.of("仓库名称不能为空");
        }
    }
}
