<template>
  <template v-if="renderable">
    <el-sub-menu v-if="hasChildren" :index="fullPath" popper-class="wms-submenu-popper">
      <template #title>
        <el-icon><component :is="icon" /></el-icon>
        <span class="menu-title">{{ title }}</span>
      </template>
      <SidebarItem
        v-for="child in visibleChildren"
        :key="`${child.path}-${child.name || ''}`"
        :item="child"
        :base-path="fullPath"
      />
    </el-sub-menu>

    <el-menu-item v-else :index="fullPath">
      <el-icon><component :is="icon" /></el-icon>
      <template #title>
        <span class="menu-title">{{ title }}</span>
      </template>
    </el-menu-item>
  </template>
</template>

<script setup>
import { computed } from 'vue'

defineOptions({ name: 'SidebarItem' })

const props = defineProps({
  item: { type: Object, required: true },
  basePath: { type: String, default: '' }
})

function joinPath(base, path) {
  if (!path) return base || '/'
  if (String(path).startsWith('/')) return path
  if (!base || base === '/') return `/${path}`
  return `${String(base).replace(/\/+$/, '')}/${path}`
}

const fullPath = computed(() => joinPath(props.basePath, props.item?.path))
const title = computed(() => props.item?.meta?.title || props.item?.name || '未命名菜单')
const icon = computed(() => props.item?.meta?.icon || 'Grid')
const hidden = computed(() => Boolean(props.item?.meta?.hidden))

const childMenus = computed(() =>
  Array.isArray(props.item?.children) ? props.item.children.filter(Boolean) : []
)
const visibleChildren = computed(() => childMenus.value.filter((c) => !c.meta?.hidden))
const hasChildren = computed(() => childMenus.value.length > 0)

/** 隐藏菜单不渲染；父菜单若子项全隐藏，则整体不渲染（避免跳到空容器） */
const renderable = computed(
  () => !hidden.value && (!hasChildren.value || visibleChildren.value.length > 0)
)
</script>

<style scoped>
.menu-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
