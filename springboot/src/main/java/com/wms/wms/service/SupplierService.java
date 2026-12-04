package com.wms.wms.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.InboundOrder;
import com.wms.wms.entity.Supplier;
import com.wms.wms.mapper.InboundOrderMapper;
import com.wms.wms.mapper.SupplierMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.List;

/** 供应商服务。 */
@Service
@RequiredArgsConstructor
public class SupplierService {

    private final SupplierMapper supplierMapper;
    private final InboundOrderMapper inboundOrderMapper;

    public PageResult<Supplier> page(MasterQuery q) {
        Page<Supplier> page = new Page<>(q.safePageNum(), q.safePageSize());
        String kw = q.getKeyword();
        return PageResult.of(supplierMapper.selectPage(page, Wrappers.<Supplier>lambdaQuery()
                .and(StringUtils.hasText(kw), w -> w
                        .like(Supplier::getSupplierCode, kw).or()
                        .like(Supplier::getSupplierName, kw).or()
                        .like(Supplier::getContact, kw))
                .eq(q.getStatus() != null, Supplier::getStatus, q.getStatus())
                .orderByAsc(Supplier::getSupplierCode)));
    }

    public List<Supplier> list() {
        return supplierMapper.selectList(Wrappers.<Supplier>lambdaQuery()
                .orderByAsc(Supplier::getSupplierCode));
    }

    public Supplier getById(Long id) {
        Supplier supplier = supplierMapper.selectById(id);
        if (supplier == null) {
            throw BizException.of("供应商不存在");
        }
        return supplier;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Supplier supplier) {
        checkRequired(supplier);
        supplier.setId(null);
        if (supplier.getStatus() == null) {
            supplier.setStatus(1);
        }
        supplier.setDelFlag(0);
        supplierMapper.insert(supplier);
        return supplier.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Supplier supplier) {
        if (supplier.getId() == null) {
            throw BizException.of("供应商ID不能为空");
        }
        getById(supplier.getId());
        checkRequired(supplier);
        supplier.setDelFlag(null);
        supplierMapper.updateById(supplier);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Supplier supplier = getById(id);
        Long orderCount = inboundOrderMapper.selectCount(Wrappers.<InboundOrder>lambdaQuery()
                .eq(InboundOrder::getSupplierId, id));
        if (orderCount != null && orderCount > 0) {
            throw BizException.of("供应商[%s]已被 %d 张入库单引用，无法删除",
                    supplier.getSupplierName(), orderCount);
        }
        supplierMapper.deleteById(id);
    }

    private void checkRequired(Supplier supplier) {
        if (!StringUtils.hasText(supplier.getSupplierCode())) {
            throw BizException.of("供应商编码不能为空");
        }
        if (!StringUtils.hasText(supplier.getSupplierName())) {
            throw BizException.of("供应商名称不能为空");
        }
    }
}
