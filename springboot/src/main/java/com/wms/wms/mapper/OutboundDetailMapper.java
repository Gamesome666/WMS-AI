package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.wms.entity.OutboundDetail;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.Map;

/** 出库单明细 */
@Mapper
public interface OutboundDetailMapper extends BaseMapper<OutboundDetail> {

    /** 明细列表（带 goodsCode/goodsName/unit/locationCode）。 */
    @Select("""
            SELECT d.id AS id,
                   d.order_id AS orderId,
                   d.goods_id AS goodsId,
                   d.location_id AS locationId,
                   d.batch_no AS batchNo,
                   d.quantity AS quantity,
                   d.price AS price,
                   d.amount AS amount,
                   d.remark AS remark,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit,
                   l.location_code AS locationCode
            FROM wms_outbound_detail d
            LEFT JOIN wms_goods g ON g.id = d.goods_id
            LEFT JOIN wms_location l ON l.id = d.location_id
            WHERE d.order_id = #{orderId}
            ORDER BY d.id
            """)
    List<Map<String, Object>> selectDetailList(@Param("orderId") Long orderId);
}
