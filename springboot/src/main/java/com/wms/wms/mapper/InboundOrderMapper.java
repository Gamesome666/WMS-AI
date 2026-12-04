package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.InboundOrder;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Map;

/** 入库单 */
@Mapper
public interface InboundOrderMapper extends BaseMapper<InboundOrder> {

    /** 单据公共查询体（带 warehouseName / supplierName）。 */
    String BASE = """
            SELECT o.id AS id,
                   o.order_no AS orderNo,
                   o.warehouse_id AS warehouseId,
                   o.supplier_id AS supplierId,
                   o.order_type AS orderType,
                   o.status AS status,
                   o.total_qty AS totalQty,
                   o.total_amount AS totalAmount,
                   o.creator AS creator,
                   o.creator_id AS creatorId,
                   o.auditor AS auditor,
                   DATE_FORMAT(o.audit_time, '%Y-%m-%d %H:%i:%s') AS auditTime,
                   DATE_FORMAT(o.inbound_time, '%Y-%m-%d %H:%i:%s') AS inboundTime,
                   o.source AS source,
                   o.remark AS remark,
                   DATE_FORMAT(o.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(o.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   w.warehouse_name AS warehouseName,
                   s.supplier_name AS supplierName
            FROM wms_inbound_order o
            LEFT JOIN wms_warehouse w ON w.id = o.warehouse_id
            LEFT JOIN wms_supplier s ON s.id = o.supplier_id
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

    /** 当日最大单号（含已作废，避免重号）。 */
    @Select("SELECT MAX(order_no) FROM wms_inbound_order WHERE order_no LIKE CONCAT(#{head}, '%')")
    String maxOrderNo(@Param("head") String head);
}
