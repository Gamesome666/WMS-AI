import { defineStore } from 'pinia'

const COLLAPSE_KEY = 'wms_sidebar_collapsed'

/** 全局 UI 状态：侧栏折叠、AI 团队编制缓存 */
export const useAppStore = defineStore('app', {
  state: () => ({
    sidebarCollapsed: localStorage.getItem(COLLAPSE_KEY) === '1',
    team: [],
    teamLoaded: false
  }),

  actions: {
    setCollapsed(value) {
      this.sidebarCollapsed = Boolean(value)
      localStorage.setItem(COLLAPSE_KEY, this.sidebarCollapsed ? '1' : '0')
    },
    toggleSidebar() {
      this.setCollapsed(!this.sidebarCollapsed)
    },
    setTeam(team) {
      this.team = Array.isArray(team) ? team : []
      this.teamLoaded = true
    }
  }
})

export default useAppStore
