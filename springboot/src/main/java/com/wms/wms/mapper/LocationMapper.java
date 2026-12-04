package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Location;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.Map;

/** 库位 */
@Mapper
public interface LocationMapper extends BaseMapper<Location> {

    /** 分页联表：带 warehouseName / areaName。 */
    @Select("""
            <script>
            SELECT l.id AS id,
                   l.warehouse_id AS warehouseId,
                   l.area_id AS areaId,
                   l.location_code AS locationCode,
                   l.location_name AS locationName,
                   l.location_type AS locationType,
                   l.max_capacity AS maxCapacity,
                   l.status AS status,
                   l.remark AS remark,
                   DATE_FORMAT(l.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(l.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   w.warehouse_name AS warehouseName,
                   a.area_name AS areaName
            FROM wms_location l
            LEFT JOIN wms_warehouse w ON w.id = l.warehouse_id
            LEFT JOIN wms_area a ON a.id = l.area_id
            <where>
                l.del_flag = 0
                <if test="q.warehouseId != null">AND l.warehouse_id = #{q.warehouseId}</if>
                <if test="q.areaId != null">AND l.area_id = #{q.areaId}</if>
                <if test="q.status != null">AND l.status = #{q.status}</if>
                <if test="q.keyword != null and q.keyword != ''">
                    AND (l.location_code LIKE CONCAT('%', #{q.keyword}, '%')
                         OR l.location_name LIKE CONCAT('%', #{q.keyword}, '%'))
                </if>
            </where>
            ORDER BY l.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageWithNames(Page<Map<String, Object>> page, @Param("q") MasterQuery q);

    /** 单据明细选库位：[{id, code, label}] */
    @Select("""
            <script>
            SELECT l.id AS id, l.location_code AS code, l.location_code AS label
            FROM wms_location l
            WHERE l.del_flag = 0 AND l.status = 1
            <if test="warehouseId != null">AND l.warehouse_id = #{warehouseId}</if>
            ORDER BY l.location_code
            </script>
            """)
    List<Map<String, Object>> selectOptions(@Param("warehouseId") Long warehouseId);
}
