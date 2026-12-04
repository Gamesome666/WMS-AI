<template>
  <div>
    <div class="flex items-center justify-between mb-2">
      <span class="font-medium text-gray-700">单据明细</span>
      <div class="flex items-center gap-3">
        <span class="text-xs text-gray-500">
          合计：<span class="text-blue-600 font-medium">{{ fmtQty(totalQty) }}</span>
          <span v-if="priceVisible"> / <span class="text-blue-600 font-medium">¥{{ fmtMoney(totalAmount) }}</span></span>
        </span>
        <el-button type="primary" plain size="small" :icon="Plus" :disabled="!warehouseId" @click="addRow">
          添加明细
        </el-button>
      </div>
    </div>

    <el-table :data="rows" border size="small" max-height="380" class="w-full">
      <el-table-column type="index" label="#" width="46" align="center" />
      <el-table-column label="商品" min-width="230">
        <template #default="{ row }">
          <GoodsSelect
            v-model="row.goodsId"
            :seed="{ id: row.goodsId, label: row.goodsCode ? `${row.goodsCode} ${row.goodsName || ''}` : row.goodsName }"
            @change="(goods) => onGoodsChange(row, goods)"
          />
        </template>
      </el-table-column>
      <el-table-column label="库位" min-width="170">
        <template #default="{ row }">
          <LocationSelect
            v-model="row.locationId"
            :warehouse-id="warehouseId"
            :seed="{ id: row.locationId, label: row.locationCode }"
          />
        </template>
      </el-table-column>
      <el-table-column label="批次号" width="150">
        <template #default="{ row }">
          <el-input v-model="row.batchNo" placeholder="批次号" maxlength="64" />
        </template>
      </el-table-column>
      <el-table-column label="数量" width="130">
        <template #default="{ row }">
          <el-input-number v-model="row.quantity" :min="0" :precision="2" :controls="false" style="width: 100%" />
        </template>
      </el-table-column>
      <el-table-column v-if="priceVisible" label="单价" width="120">
        <template #default="{ row }">
          <el-input-number v-model="row.price" :min="0" :precision="2" :controls="false" style="width: 100%" />
        </template>
      </el-table-column>
      <el-table-column v-if="priceVisible" label="金额" width="110" align="right">
        <template #default="{ row }">
          <span>{{ fmtMoney(num(row.quantity) * num(row.price)) }}</span>
        </template>
      </el-table-column>
      <el-table-column v-if="dateVisible" label="生产日期" width="150">
        <template #default="{ row }">
          <el-date-picker
            v-model="row.productionDate"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="生产日期"
            style="width: 100%"
          />
        </template>
      </el-table-column>
      <el-table-column v-if="dateVisible" label="到期日" width="150">
        <template #default="{ row }">
          <el-date-picker
            v-model="row.expiryDate"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="到期日"
            style="width: 100%"
          />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="70" align="center" fixed="right">
        <template #default="{ $index }">
          <el-button link type="danger" size="small" @click="removeRow($index)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="请点击「添加明细」录入商品" :image-size="70" />
      </template>
    </el-table>
  </div>
</template>

<script setup>
/**
 * 单据明细编辑器（入库 / 出库共用）
 * rows 为父组件传入的可变数组，行内直接编辑，结构：
 * { goodsId, goodsCode, goodsName, unit, batchManaged, locationId, locationCode,
 *   batchNo, quantity, price, productionDate, expiryDate, remark }
 */
import { computed } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import GoodsSelect from './GoodsSelect.vue'
import LocationSelect from './LocationSelect.vue'
import { fmtMoney, fmtQty, num } from './common'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  warehouseId: { type: [Number, String], default: null },
  priceVisible: { type: Boolean, default: true },
  dateVisible: { type: Boolean, default: true }
})

const totalQty = computed(() => props.rows.reduce((sum, row) => sum + num(row.quantity), 0))
const totalAmount = computed(() =>
  props.rows.reduce((sum, row) => sum + num(row.quantity) * num(row.price), 0)
)

function addRow() {
  props.rows.push({
    goodsId: null,
    goodsCode: '',
    goodsName: '',
    unit: '',
    batchManaged: undefined,
    locationId: null,
    locationCode: '',
    batchNo: '',
    quantity: 1,
    price: 0,
    productionDate: null,
    expiryDate: null,
    remark: ''
  })
}

function removeRow(index) {
  props.rows.splice(index, 1)
}

function onGoodsChange(row, goods) {
  if (!goods) {
    row.goodsCode = ''
    row.goodsName = ''
    row.unit = ''
    row.batchManaged = undefined
    return
  }
  row.goodsCode = goods.goodsCode || ''
  row.goodsName = goods.goodsName || ''
  row.unit = goods.unit || ''
  row.batchManaged = goods.batchManaged
  if (props.priceVisible && !num(row.price)) {
    row.price = num(goods.purchasePrice)
  }
  // 商品启用保质期时，按生产日期自动推算到期日（后端也会兜一次）
  if (props.dateVisible && !row.expiryDate && row.productionDate && num(goods.shelfLifeDays) > 0) {
    row.expiryDate = addDays(row.productionDate, num(goods.shelfLifeDays))
  }
}

function addDays(dateText, days) {
  const date = new Date(`${dateText}T00:00:00`)
  if (Number.isNaN(date.getTime())) return null
  date.setDate(date.getDate() + days)
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}
</script>
