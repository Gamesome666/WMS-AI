package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.wms.entity.CheckDetail;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.Map;

/** 盘点明细 */
@Mapper
public interface CheckDetailMapper extends BaseMapper<CheckDetail> {

    /** 明细列表（带 locationCode/goodsCode/goodsName/unit）。 */
    @Select("""
            SELECT d.id AS id,
                   d.check_id AS checkId,
                   d.location_id AS locationId,
                   d.goods_id AS goodsId,
                   d.batch_no AS batchNo,
                   d.book_qty AS bookQty,
                   d.actual_qty AS actualQty,
                   d.diff_qty AS diffQty,
                   d.remark AS remark,
                   l.location_code AS locationCode,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit
            FROM wms_check_detail d
            LEFT JOIN wms_location l ON l.id = d.location_id
            LEFT JOIN wms_goods g ON g.id = d.goods_id
            WHERE d.check_id = #{checkId}
            ORDER BY l.location_code, d.id
            """)
    List<Map<String, Object>> selectDetailList(@Param("checkId") Long checkId);
}
