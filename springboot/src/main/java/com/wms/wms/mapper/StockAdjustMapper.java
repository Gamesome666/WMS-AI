package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.StockAdjust;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Map;

/** 库存调整单 */
@Mapper
public interface StockAdjustMapper extends BaseMapper<StockAdjust> {

    String BASE = """
            SELECT o.id AS id,
                   o.order_no AS orderNo,
                   o.warehouse_id AS warehouseId,
                   o.location_id AS locationId,
                   o.goods_id AS goodsId,
                   o.batch_no AS batchNo,
                   o.adjust_type AS adjustType,
                   o.before_qty AS beforeQty,
                   o.adjust_qty AS adjustQty,
                   o.after_qty AS afterQty,
                   o.reason AS reason,
                   o.status AS status,
                   o.creator AS creator,
                   o.creator_id AS creatorId,
                   o.auditor AS auditor,
                   DATE_FORMAT(o.audit_time, '%Y-%m-%d %H:%i:%s') AS auditTime,
                   DATE_FORMAT(o.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(o.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   w.warehouse_name AS warehouseName,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit,
                   l.location_code AS locationCode
            FROM wms_stock_adjust o
            LEFT JOIN wms_warehouse w ON w.id = o.warehouse_id
            LEFT JOIN wms_goods g ON g.id = o.goods_id
            LEFT JOIN wms_location l ON l.id = o.location_id
            """;

    @Select("<script>" + BASE + """
            <where>
                o.del_flag = 0
                <if test="q.orderNo != null and q.orderNo != ''">AND o.order_no LIKE CONCAT('%', #{q.orderNo}, '%')</if>
                <if test="q.status != null">AND o.status = #{q.status}</if>
                <if test="q.adjustType != null and q.adjustType != ''">AND o.adjust_type = #{q.adjustType}</if>
                <if test="q.warehouseId != null">AND o.warehouse_id = #{q.warehouseId}</if>
                <if test="q.goodsId != null">AND o.goods_id = #{q.goodsId}</if>
                <if test="q.beginTime != null and q.beginTime != ''">AND o.create_time &gt;= #{q.beginTime}</if>
                <if test="q.endTime != null and q.endTime != ''">AND o.create_time &lt;= #{q.endTime}</if>
            </where>
            ORDER BY o.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageOrder(Page<Map<String, Object>> page, @Param("q") OrderQuery q);

    @Select(BASE + "WHERE o.id = #{id} AND o.del_flag = 0")
    Map<String, Object> selectOrderDetail(@Param("id") Long id);

    @Select("SELECT MAX(order_no) FROM wms_stock_adjust WHERE order_no LIKE CONCAT(#{head}, '%')")
    String maxOrderNo(@Param("head") String head);
}
