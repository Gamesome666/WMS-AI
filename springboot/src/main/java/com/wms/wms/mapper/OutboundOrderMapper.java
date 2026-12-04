package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.OutboundOrder;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Map;

/** 出库单 */
@Mapper
public interface OutboundOrderMapper extends BaseMapper<OutboundOrder> {

    String BASE = """
            SELECT o.id AS id,
                   o.order_no AS orderNo,
                   o.warehouse_id AS warehouseId,
                   o.customer_id AS customerId,
                   o.order_type AS orderType,
                   o.status AS status,
                   o.total_qty AS totalQty,
                   o.total_amount AS totalAmount,
                   o.creator AS creator,
                   o.creator_id AS creatorId,
                   o.auditor AS auditor,
                   DATE_FORMAT(o.audit_time, '%Y-%m-%d %H:%i:%s') AS auditTime,
                   DATE_FORMAT(o.outbound_time, '%Y-%m-%d %H:%i:%s') AS outboundTime,
                   o.source AS source,
                   o.remark AS remark,
                   DATE_FORMAT(o.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(o.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   w.warehouse_name AS warehouseName,
                   c.customer_name AS customerName
            FROM wms_outbound_order o
            LEFT JOIN wms_warehouse w ON w.id = o.warehouse_id
            LEFT JOIN wms_customer c ON c.id = o.customer_id
            """;

    @Select("<script>" + BASE + """
            <where>
                o.del_flag = 0
                <if test="q.orderNo != null and q.orderNo != ''">AND o.order_no LIKE CONCAT('%', #{q.orderNo}, '%')</if>
                <if test="q.status != null">AND o.status = #{q.status}</if>
                <if test="q.warehouseId != null">AND o.warehouse_id = #{q.warehouseId}</if>
                <if test="q.beginTime != null and q.beginTime != ''">AND o.create_time &gt;= #{q.beginTime}</if>
                <if test="q.endTime != null and q.endTime != ''">AND o.create_time &lt;= #{q.endTime}</if>
                <if test="q.source != null and q.source != ''">AND o.source = #{q.source}</if>
            </where>
            ORDER BY o.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageOrder(Page<Map<String, Object>> page, @Param("q") OrderQuery q);

    @Select(BASE + "WHERE o.id = #{id} AND o.del_flag = 0")
    Map<String, Object> selectOrderDetail(@Param("id") Long id);

    @Select("SELECT MAX(order_no) FROM wms_outbound_order WHERE order_no LIKE CONCAT(#{head}, '%')")
    String maxOrderNo(@Param("head") String head);
}
