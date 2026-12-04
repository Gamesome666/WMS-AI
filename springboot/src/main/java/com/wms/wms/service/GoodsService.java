package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.InboundDetail;
import com.wms.wms.entity.OutboundDetail;
import com.wms.wms.entity.Stock;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.InboundDetailMapper;
import com.wms.wms.mapper.OutboundDetailMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.support.Nums;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

/** 商品档案服务。 */
@Service
@RequiredArgsConstructor
public class GoodsService {

    private final GoodsMapper goodsMapper;
    private final StockMapper stockMapper;
    private final InboundDetailMapper inboundDetailMapper;
    private final OutboundDetailMapper outboundDetailMapper;

    public PageResult<Map<String, Object>> page(MasterQuery q) {
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = goodsMapper.pageWithCategory(page, q);
        return Pages.of(result);
    }

    public List<Goods> list() {
        return goodsMapper.selectList(Wrappers.<Goods>lambdaQuery()
                .orderByAsc(Goods::getGoodsCode));
    }

    public Goods getById(Long id) {
        Goods goods = goodsMapper.selectById(id);
        if (goods == null) {
            throw BizException.of("商品不存在");
        }
        return goods;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Goods goods) {
        checkRequired(goods);
        goods.setId(null);
        goods.setDelFlag(0);
        if (goods.getStatus() == null) {
            goods.setStatus(1);
        }
        if (!StringUtils.hasText(goods.getUnit())) {
            goods.setUnit("件");
        }
        if (goods.getBatchManaged() == null) {
            goods.setBatchManaged(1);
        }
        if (goods.getShelfLifeDays() == null) {
            goods.setShelfLifeDays(0);
        }
        if (goods.getSafetyStockMin() == null) {
            goods.setSafetyStockMin(BigDecimal.ZERO);
        }
        if (goods.getSafetyStockMax() == null) {
            goods.setSafetyStockMax(BigDecimal.ZERO);
        }
        goodsMapper.insert(goods);
        return goods.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Goods goods) {
        if (goods.getId() == null) {
            throw BizException.of("商品ID不能为空");
        }
        getById(goods.getId());
        checkRequired(goods);
        goods.setDelFlag(null);
        goodsMapper.updateById(goods);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Goods goods = getById(id);
        Long stockCount = stockMapper.selectCount(Wrappers.<Stock>lambdaQuery()
                .eq(Stock::getGoodsId, id));
        if (stockCount != null && stockCount > 0) {
            throw BizException.of("商品[%s]还有 %d 条库存记录，无法删除", goods.getGoodsName(), stockCount);
        }
        Long inCount = inboundDetailMapper.selectCount(Wrappers.<InboundDetail>lambdaQuery()
                .eq(InboundDetail::getGoodsId, id));
        if (inCount != null && inCount > 0) {
            throw BizException.of("商品[%s]已被入库单引用，无法删除", goods.getGoodsName());
        }
        Long outCount = outboundDetailMapper.selectCount(Wrappers.<OutboundDetail>lambdaQuery()
                .eq(OutboundDetail::getGoodsId, id));
        if (outCount != null && outCount > 0) {
            throw BizException.of("商品[%s]已被出库单引用，无法删除", goods.getGoodsName());
        }
        goodsMapper.deleteById(id);
    }

    /** 安全库存上下限文本（校验用）。 */
    public void checkSafetyRange(BigDecimal min, BigDecimal max) {
        if (min != null && max != null && max.compareTo(BigDecimal.ZERO) > 0
                && min.compareTo(max) > 0) {
            throw BizException.of("安全库存下限 %s 不能大于上限 %s",
                    Nums.text(min), Nums.text(max));
        }
    }

    private void checkRequired(Goods goods) {
        if (!StringUtils.hasText(goods.getGoodsCode())) {
            throw BizException.of("商品编码不能为空");
        }
        if (!StringUtils.hasText(goods.getGoodsName())) {
            throw BizException.of("商品名称不能为空");
        }
        if (goods.getCategoryId() == null) {
            throw BizException.of("商品分类不能为空");
        }
    }
}
