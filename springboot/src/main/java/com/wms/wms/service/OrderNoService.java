package com.wms.wms.service;

import com.wms.common.BizException;
import com.wms.wms.mapper.CheckOrderMapper;
import com.wms.wms.mapper.FreezeOrderMapper;
import com.wms.wms.mapper.InboundOrderMapper;
import com.wms.wms.mapper.OutboundOrderMapper;
import com.wms.wms.mapper.StockAdjustMapper;
import com.wms.wms.mapper.TransferOrderMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;

/**
 * 单号生成：前缀 + yyyyMMdd + 4 位当日流水。
 * <p>取当日 MAX(order_no) + 1，方法加锁避免并发重号。</p>
 */
@Service
@RequiredArgsConstructor
public class OrderNoService {

    public static final String INBOUND = "RK";
    public static final String OUTBOUND = "CK";
    public static final String TRANSFER = "YK";
    public static final String ADJUST = "TZ";
    public static final String CHECK = "PD";
    public static final String FREEZE = "DJ";

    private static final DateTimeFormatter DAY = DateTimeFormatter.ofPattern("yyyyMMdd");

    private final InboundOrderMapper inboundOrderMapper;
    private final OutboundOrderMapper outboundOrderMapper;
    private final TransferOrderMapper transferOrderMapper;
    private final StockAdjustMapper stockAdjustMapper;
    private final CheckOrderMapper checkOrderMapper;
    private final FreezeOrderMapper freezeOrderMapper;

    /** 生成下一个单号。 */
    public synchronized String next(String prefix) {
        String head = prefix + LocalDate.now().format(DAY);
        String max = switch (prefix) {
            case INBOUND -> inboundOrderMapper.maxOrderNo(head);
            case OUTBOUND -> outboundOrderMapper.maxOrderNo(head);
            case TRANSFER -> transferOrderMapper.maxOrderNo(head);
            case ADJUST -> stockAdjustMapper.maxOrderNo(head);
            case CHECK -> checkOrderMapper.maxOrderNo(head);
            case FREEZE -> freezeOrderMapper.maxOrderNo(head);
            default -> throw BizException.of("不支持的单号前缀: " + prefix);
        };
        int seq = 1;
        if (max != null && max.length() > head.length()) {
            try {
                seq = Integer.parseInt(max.substring(head.length())) + 1;
            } catch (NumberFormatException ignored) {
                seq = 1;
            }
        }
        return head + String.format("%04d", seq);
    }
}
