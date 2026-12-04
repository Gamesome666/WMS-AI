package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.security.UserContext;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.dto.TransferForm;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.TransferOrder;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.TransferOrderMapper;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

/** 移库服务：0草稿 → 2已移库 / 3已作废。 */
@Service
@RequiredArgsConstructor
public class TransferService {

    private final TransferOrderMapper orderMapper;
    private final LocationMapper locationMapper;
    private final GoodsMapper goodsMapper;
    private final OrderNoService orderNoService;
    private final StockService stockService;

    public PageResult<Map<String, Object>> page(OrderQuery q) {
        normalizeTime(q);
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = orderMapper.pageOrder(page, q);
        return Pages.of(result);
    }

    public Map<String, Object> detail(Long id) {
        Map<String, Object> order = orderMapper.selectOrderDetail(id);
        if (order == null) {
            throw BizException.of("移库单不存在");
        }
        return order;
    }

    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> create(TransferForm form) {
        validate(form);
        TransferOrder order = new TransferOrder();
        order.setOrderNo(orderNoService.next(OrderNoService.TRANSFER));
        apply(order, form);
        order.setStatus(0);
        order.setCreator(UserContext.username());
        order.setCreatorId(UserContext.get() == null ? null : UserContext.get().getUserId());
        order.setDelFlag(0);
        orderMapper.insert(order);

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("id", order.getId());
        res.put("orderNo", order.getOrderNo());
        return res;
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Long id, TransferForm form) {
        TransferOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可修改");
        }
        validate(form);
        apply(order, form);
        orderMapper.updateById(order);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        TransferOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可删除");
        }
        orderMapper.deleteById(id);
    }

    /** 审核：源库位出库 + 目标库位入库，两条 biz_type='transfer' 流水。 */
    @Transactional(rollbackFor = Exception.class)
    public void audit(Long id) {
        TransferOrder order = requireEntity(id);
        Integer status = order.getStatus();
        if (!Integer.valueOf(0).equals(status) && !Integer.valueOf(1).equals(status)) {
            throw BizException.of("单据状态不允许审核");
        }
        if (order.getFromLocationId().equals(order.getToLocationId())) {
            throw BizException.of("源库位与目标库位不能相同");
        }
        Location from = locationMapper.selectById(order.getFromLocationId());
        Location to = locationMapper.selectById(order.getToLocationId());
        if (from == null || to == null) {
            throw BizException.of("移库库位不存在");
        }
        String operator = UserContext.username();
        stockService.stockOut(order.getWarehouseId(), from.getAreaId(), from.getId(), order.getGoodsId(),
                order.getBatchNo(), order.getQuantity(), operator, "transfer", order.getOrderNo());
        stockService.stockIn(order.getWarehouseId(), to.getAreaId(), to.getId(), order.getGoodsId(),
                order.getBatchNo(), order.getQuantity(), null, null, operator, "transfer", order.getOrderNo());

        order.setStatus(2);
        order.setAuditor(operator);
        order.setAuditTime(LocalDateTime.now());
        orderMapper.updateById(order);
    }

    /** 作废：0/1 → 3 */
    @Transactional(rollbackFor = Exception.class)
    public void voidOrder(Long id) {
        TransferOrder order = requireEntity(id);
        Integer status = order.getStatus();
        if (!Integer.valueOf(0).equals(status) && !Integer.valueOf(1).equals(status)) {
            throw BizException.of("当前单据状态不允许作废");
        }
        order.setStatus(3);
        orderMapper.updateById(order);
    }

    private TransferOrder requireEntity(Long id) {
        TransferOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw BizException.of("移库单不存在");
        }
        return order;
    }

    private void validate(TransferForm form) {
        if (form.getWarehouseId() == null) {
            throw BizException.of("移库仓库不能为空");
        }
        if (form.getFromLocationId() == null) {
            throw BizException.of("源库位不能为空");
        }
        if (form.getToLocationId() == null) {
            throw BizException.of("目标库位不能为空");
        }
        if (form.getFromLocationId().equals(form.getToLocationId())) {
            throw BizException.of("源库位与目标库位不能相同");
        }
        if (form.getGoodsId() == null) {
            throw BizException.of("移库商品不能为空");
        }
        if (form.getQuantity() == null || form.getQuantity().compareTo(BigDecimal.ZERO) <= 0) {
            throw BizException.of("移库数量必须大于 0");
        }
        Location from = locationMapper.selectById(form.getFromLocationId());
        if (from == null) {
            throw BizException.of("源库位不存在");
        }
        Location to = locationMapper.selectById(form.getToLocationId());
        if (to == null) {
            throw BizException.of("目标库位不存在");
        }
        if (!form.getWarehouseId().equals(from.getWarehouseId())
                || !form.getWarehouseId().equals(to.getWarehouseId())) {
            throw BizException.of("库位[%s]/[%s]不属于所选仓库", from.getLocationCode(), to.getLocationCode());
        }
        Goods goods = goodsMapper.selectById(form.getGoodsId());
        if (goods == null) {
            throw BizException.of("移库商品不存在");
        }
        if (Integer.valueOf(1).equals(goods.getBatchManaged()) && !StringUtils.hasText(form.getBatchNo())) {
            throw BizException.of("商品[%s]为批次管理商品，必须填写批次号", goods.getGoodsName());
        }
    }

    private void apply(TransferOrder order, TransferForm form) {
        order.setWarehouseId(form.getWarehouseId());
        order.setFromLocationId(form.getFromLocationId());
        order.setToLocationId(form.getToLocationId());
        order.setGoodsId(form.getGoodsId());
        order.setBatchNo(form.getBatchNo());
        order.setQuantity(form.getQuantity());
        order.setRemark(form.getRemark());
    }

    private void normalizeTime(OrderQuery q) {
        if (StringUtils.hasText(q.getEndTime()) && q.getEndTime().length() == 10) {
            q.setEndTime(q.getEndTime() + " 23:59:59");
        }
        if (StringUtils.hasText(q.getBeginTime()) && q.getBeginTime().length() == 10) {
            q.setBeginTime(q.getBeginTime() + " 00:00:00");
        }
    }
}
