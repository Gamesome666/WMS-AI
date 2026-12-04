package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.security.UserContext;
import com.wms.wms.dto.FreezeForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.FreezeOrder;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.Location;
import com.wms.wms.mapper.FreezeOrderMapper;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

/** 库存冻结/解冻服务：1冻结中 → 2已解冻。 */
@Service
@RequiredArgsConstructor
public class FreezeService {

    private final FreezeOrderMapper orderMapper;
    private final LocationMapper locationMapper;
    private final GoodsMapper goodsMapper;
    private final OrderNoService orderNoService;
    private final StockService stockService;

    public PageResult<Map<String, Object>> page(OrderQuery q) {
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = orderMapper.pageOrder(page, q);
        return Pages.of(result);
    }

    /** 冻结：校验 freezeQty <= quantity - frozen_qty，frozen_qty += n，流水 change_qty=0。 */
    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> create(FreezeForm form) {
        validate(form);
        String orderNo = orderNoService.next(OrderNoService.FREEZE);
        String operator = UserContext.username();
        stockService.changeFrozen(form.getWarehouseId(), form.getLocationId(), form.getGoodsId(),
                form.getBatchNo(), form.getFreezeQty(), operator, "freeze", orderNo);

        FreezeOrder order = new FreezeOrder();
        order.setOrderNo(orderNo);
        order.setWarehouseId(form.getWarehouseId());
        order.setLocationId(form.getLocationId());
        order.setGoodsId(form.getGoodsId());
        order.setBatchNo(form.getBatchNo());
        order.setFreezeQty(form.getFreezeQty());
        order.setStatus(1);
        order.setReason(form.getReason());
        order.setCreator(operator);
        order.setCreatorId(UserContext.get() == null ? null : UserContext.get().getUserId());
        order.setDelFlag(0);
        orderMapper.insert(order);

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("id", order.getId());
        res.put("orderNo", order.getOrderNo());
        return res;
    }

    /** 解冻：frozen_qty -= freezeQty，status=2，流水 biz_type='unfreeze'。 */
    @Transactional(rollbackFor = Exception.class)
    public void unfreeze(Long id) {
        FreezeOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw BizException.of("冻结单不存在");
        }
        if (!Integer.valueOf(1).equals(order.getStatus())) {
            throw BizException.of("当前冻结单已解冻，不能重复操作");
        }
        String operator = UserContext.username();
        stockService.changeFrozen(order.getWarehouseId(), order.getLocationId(), order.getGoodsId(),
                order.getBatchNo(), order.getFreezeQty().negate(), operator, "unfreeze", order.getOrderNo());

        order.setStatus(2);
        order.setUnfreezeBy(operator);
        order.setUnfreezeTime(LocalDateTime.now());
        orderMapper.updateById(order);
    }

    private void validate(FreezeForm form) {
        if (form.getWarehouseId() == null) {
            throw BizException.of("冻结仓库不能为空");
        }
        if (form.getLocationId() == null) {
            throw BizException.of("冻结库位不能为空");
        }
        if (form.getGoodsId() == null) {
            throw BizException.of("冻结商品不能为空");
        }
        if (form.getFreezeQty() == null || form.getFreezeQty().compareTo(BigDecimal.ZERO) <= 0) {
            throw BizException.of("冻结数量必须大于 0");
        }
        Location loc = locationMapper.selectById(form.getLocationId());
        if (loc == null) {
            throw BizException.of("冻结库位不存在");
        }
        if (!form.getWarehouseId().equals(loc.getWarehouseId())) {
            throw BizException.of("库位[%s]不属于所选仓库", loc.getLocationCode());
        }
        Goods goods = goodsMapper.selectById(form.getGoodsId());
        if (goods == null) {
            throw BizException.of("冻结商品不存在");
        }
        if (Integer.valueOf(1).equals(goods.getBatchManaged()) && !StringUtils.hasText(form.getBatchNo())) {
            throw BizException.of("商品[%s]为批次管理商品，必须填写批次号", goods.getGoodsName());
        }
    }
}
