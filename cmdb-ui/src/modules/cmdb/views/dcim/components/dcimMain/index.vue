<template>
  <div class="dcim-main" ref="rackMainRef">
    <div v-if="!roomId" class="dcim-main-null">
      <img class="dcim-main-null-img" :src="require(`@/modules/cmdb/assets/dcim/dcim_null.png`)">
      <div class="dcim-main-null-tip">{{ $t('noData') }}</div>
      <div class="dcim-main-null-tip2">{{ $t('cmdb.dcim.roomNullTip') }}</div>
    </div>

    <template v-else>
      <DCIMStats :statsData="statsData" />

      <div class="dcim-main-row">
        <div class="dcim-main-filter">
          <a-button
            type="primary"
            class="dcim-main-row-addPage"
            :disabled="layoutLoading"
            @click="addPage"
          >
            <a-icon type="plus" />
            {{ $t('cmdb.dcim.addModulePage') }}
          </a-button>

          <a-select
            class="dcim-main-row-select"
            :getPopupContainer="(trigger) => trigger.parentElement"
            :value="activePageId"
            :disabled="layoutLoading"
            :placeholder="$t('cmdb.dcim.selectLayoutPage')"
            @change="handlePageChange"
          >
            <a-icon slot="suffixIcon" type="caret-down" />
            <a-select-option
              v-for="page in layoutPages"
              :key="page.id"
              :value="page.id"
            >
              {{ page.name }}
            </a-select-option>
          </a-select>

          <a-tooltip :title="$t('cmdb.dcim.renameLayoutPage')">
            <a-button
              type="link"
              class="dcim-main-row-pageBtn"
              :disabled="!currentPage"
              @click="openPageModal"
            >
              <a-icon type="edit" />
            </a-button>
          </a-tooltip>
          <a-tooltip :title="$t('cmdb.dcim.deleteLayoutPage')">
            <a-button
              type="link"
              class="dcim-main-row-pageBtn"
              :disabled="layoutPages.length <= 1"
              @click="deleteCurrentPage"
            >
              <a-icon type="delete" />
            </a-button>
          </a-tooltip>
        </div>

        <div class="dcim-main-row-right">
          <div class="dcim-main-layout">
            <div
              v-for="(item) in layoutList"
              :key="item.value"
              :title="$t(item.title)"
              :class="['dcim-main-layout-item', currentLayout === item.value ?'dcim-main-layout-item-active' : '']"
              @click="handleChangeLayout(item.value)"
            >
              <ops-icon :type="item.icon" />
            </div>
          </div>

          <a-button
            v-if="dcim3dModel"
            type="primary"
            ghost
            @click="open3D"
          >
            <a-icon type="deployment-unit" />
            {{ $t('cmdb.dcim.rack3D') }}
          </a-button>

          <a-button
            type="primary"
            class="ops-button-ghost"
            ghost
            @click="addRack"
          >
            <a-icon type="plus-circle" />
            {{ $t('cmdb.dcim.addRack') }}
          </a-button>
        </div>
      </div>

      <div
        class="rack-wrap"
      >
        <RackGrid
          v-if="currentLayout === 'grid'"
          :rackList="currentPageRackList"
          :positions="currentPagePositions"
          :roomId="roomId"
          :unassignedRackList="unassignedRackList"
          :hasUnsavedChanges="layoutDirty"
          :isSaving="layoutSaving"
          :layoutLoading="layoutLoading"
          @save="saveLayoutData"
          @addRacks="handleAddRacks"
          @removeRack="handleRemoveRack"
          @moveRack="handleMoveRack"
          @openRackDetail="openRackDetail"
        />
      </div>

      <a-modal
        v-model="frontBoardVisible"
        :width="'90vw'"
        :footer="null"
        :title="frontBoardTitle"
        :bodyStyle="{ height: 'calc(100vh - 130px)', overflow: 'auto', padding: '0 12px 12px' }"
        wrapClassName="dcim-front-board-modal"
        destroyOnClose
      >
        <RackFrontBoard
          :roomId="roomId"
          :rackList="currentPageRackList"
          :rackPositions="currentPagePositions"
          :rackCITYpe="rackCITYpe"
          @openRackDetail="openRackDetail"
        />
      </a-modal>

      <a-modal
        v-model="pageModalVisible"
        :title="$t('cmdb.dcim.renameLayoutPage')"
        :width="420"
        :destroyOnClose="true"
        @ok="submitPageModal"
      >
        <a-input
          v-model="pageNameInput"
          :placeholder="$t('cmdb.dcim.layoutPageNamePlaceholder')"
          :maxLength="50"
          @pressEnter="submitPageModal"
        />
      </a-modal>

      <RackDetail
        ref="rackDetailRef"
        :roomId="roomId"
        :rackCITYpe="rackCITYpe"
        :rackList="rackList"
        @openForm="(data) => $emit('openForm', data)"
        @refreshRackList="getRackList"
      />
    </template>
  </div>
</template>

<script>
import { DCIM_TYPE } from '../../constants.js'
import { findModelByRoomName } from '@/modules/cmdb/views/dcim3d/models.js'
import { getDCIMRacks, loadLayout, saveLayout } from '@/modules/cmdb/api/dcim.js'

import DCIMStats from './dcimStats.vue'
import RackGrid from './rackGrid.vue'
import RackFrontBoard from './rackFrontBoard.vue'
import RackDetail from '../rackDetail/index.vue'

const LAYOUT_GRID_COL_WIDTH = 100
const LAYOUT_GRID_ROW_HEIGHT = 120
const LAYOUT_GRID_COL_COUNT = 8

export default {
  name: 'DCIMMain',
  components: {
    DCIMStats,
    RackGrid,
    RackFrontBoard,
    RackDetail
  },
  props: {
    roomId: {
      type: String,
      default: ''
    },
    // 当前选中机房节点的名称，用于判断是否有对应的 3D 模型
    roomName: {
      type: String,
      default: ''
    },
    attrObj: {
      type: Object,
      default: () => {}
    },
    rackCITYpe: {
      type: Object,
      default: () => {}
    },
    preferenceAttrList: {
      type: Array,
      default: () => []
    }
  },
  data() {
    return {
      rackList: [],

      statsData: {},

      currentLayout: 'grid',
      frontBoardVisible: false,
      // 布局文档：一个机房一份布局数据，内部按 pages 分页
      layoutDoc: {
        version: 2,
        activePageId: '',
        pages: []
      },
      layoutLoaded: false,
      layoutLoading: false,
      layoutSaving: false,
      layoutDirty: false,
      layoutLoadToken: 0,

      pageModalVisible: false,
      pageNameInput: '',

      // 第二项已由「机架列表」改为「前视图总览」，点击直接打开弹窗
      layoutList: [
        {
          value: 'grid',
          icon: 'veops-map_view',
          title: 'cmdb.dcim.rackLayoutGrid'
        },
        {
          value: 'front',
          icon: 'veops-front',
          title: 'cmdb.dcim.frontBoard'
        }
      ]
    }
  },
  computed: {
    dcim3dModel() {
      return findModelByRoomName(this.roomName)
    },

    layoutPages() {
      return this.layoutDoc.pages || []
    },
    activePageId() {
      return this.layoutDoc.activePageId
    },
    currentPage() {
      const pages = this.layoutPages
      return pages.find((page) => page.id === this.layoutDoc.activePageId) || pages[0] || null
    },
    currentPagePositions() {
      return this.currentPage?.rackPositions || []
    },
    assignedRackNames() {
      const names = new Set()
      this.layoutPages.forEach((page) => {
        (page.rackPositions || []).forEach((pos) => {
          if (pos?.rackName) {
            names.add(pos.rackName)
          }
        })
      })
      return names
    },
    currentPageRackList() {
      const rackByName = new Map((this.rackList || []).map((rack) => [rack.name, rack]))
      const seen = new Set()
      const list = []

      this.currentPagePositions.forEach((pos) => {
        const rack = rackByName.get(pos.rackName)
        if (rack && !seen.has(pos.rackName)) {
          seen.add(pos.rackName)
          list.push(rack)
        }
      })

      return list
    },
    unassignedRackList() {
      const assigned = this.assignedRackNames
      return (this.rackList || []).filter((rack) => !assigned.has(rack.name))
    },
    frontBoardTitle() {
      const pageName = this.currentPage?.name
      return pageName ? `${this.$t('cmdb.dcim.frontBoard')} - ${pageName}` : this.$t('cmdb.dcim.frontBoard')
    }
  },
  provide() {
    return {
      getRackList: this.getRackList,
      handleSearch: this.getRackList,
      attrList: () => {
        return this?.attrObj?.attributes || []
      },
      attributes: () => {
        return this.attrObj
      }
    }
  },
  watch: {
    roomId: {
      immediate: true,
      deep: true,
      handler(id) {
        this.layoutLoadToken += 1
        this.resetLayoutState()
        if (id) {
          this.initData()
        } else {
          this.rackList = []
          this.statsData = {}
        }
      }
    }
  },
  methods: {
    resetLayoutState() {
      this.layoutDoc = {
        version: 2,
        activePageId: '',
        pages: []
      }
      this.layoutLoaded = false
      this.layoutLoading = false
      this.layoutSaving = false
      this.layoutDirty = false
      this.pageModalVisible = false
      this.pageNameInput = ''
    },

    async initData() {
      const roomId = this.roomId
      this.layoutLoading = true

      try {
        await this.getRackList()
        if (roomId !== this.roomId) {
          return
        }
        await this.loadLayoutDoc(roomId)
      } catch (error) {
        console.log('initData error', error)
      } finally {
        if (roomId === this.roomId) {
          this.layoutLoading = false
        }
      }
    },

    async getRackList() {
      const roomId = this.roomId
      const res = await getDCIMRacks(roomId)
      if (roomId !== this.roomId) {
        return
      }
      const rackList = res?.result || []

      const jsonAttrList = this.preferenceAttrList.filter((attr) => attr.value_type === '6')
      rackList.forEach((item) => {
        item.free_u_count = item.free_u_count ?? 0
        item.u_count = item.u_count ?? 0
        item.u_used_count = item.u_count - item.free_u_count
        item.u_used_ratio = item.u_used_count > 0 && item.u_count > 0 ? Math.round((item.u_used_count / item.u_count) * 100) : 0

        jsonAttrList.forEach(
          (jsonAttr) => (item[jsonAttr.name] = item[jsonAttr.name] ? JSON.stringify(item[jsonAttr.name]) : '')
        )
      })

      this.rackList = rackList
      this.statsData = res?.counter || {}

      if (this.layoutLoaded) {
        this.syncLayoutWithRacks()
      }
    },

    async loadLayoutDoc(roomId) {
      const token = this.layoutLoadToken
      let rawLayout = {}

      try {
        const res = await loadLayout({ layoutName: roomId })
        rawLayout = res?.layout?.layoutData || {}
      } catch (error) {
        console.log('load rack layout fail', error)
      }

      if (token !== this.layoutLoadToken || roomId !== this.roomId) {
        return
      }

      this.layoutDoc = this.normalizeLayout(rawLayout)
      this.layoutLoaded = true
      this.layoutDirty = false
    },

    normalizeLayout(rawLayout) {
      let raw = rawLayout
      if (typeof raw === 'string') {
        try {
          raw = JSON.parse(raw)
        } catch (error) {
          raw = {}
        }
      }
      raw = raw && typeof raw === 'object' ? raw : {}

      const normalizePositions = (list) => (Array.isArray(list) ? list : [])
        .filter((item) => item && item.rackName)
        .map((item) => ({
          rackName: item.rackName,
          x: Number(item.x) || 0,
          y: Number(item.y) || 0
        }))

      let pages = []
      if (Array.isArray(raw.pages) && raw.pages.length) {
        const usedIds = new Set()
        pages = raw.pages.map((page, index) => {
          let id = page?.id ? String(page.id) : `page_${index + 1}`
          while (usedIds.has(id)) {
            id = `${id}_${index + 1}`
          }
          usedIds.add(id)
          return {
            id,
            name: (page?.name && String(page.name).trim()) || `布局${index + 1}`,
            rackPositions: normalizePositions(page?.rackPositions)
          }
        })
      } else if (Array.isArray(raw.rackPositions) && raw.rackPositions.length) {
        // 兼容旧版单页布局：整份 rackPositions 作为默认页
        pages = [{
          id: 'default',
          name: '默认布局',
          rackPositions: normalizePositions(raw.rackPositions)
        }]
      } else {
        // 从未保存过布局的机房：默认把所有机架放进首页，保持原有展示
        pages = [{
          id: 'default',
          name: '默认布局',
          rackPositions: this.buildDefaultPositions(this.rackList)
        }]
      }

      const activePageId = pages.some((page) => page.id === raw.activePageId)
        ? raw.activePageId
        : pages[0].id

      return {
        version: 2,
        activePageId,
        pages
      }
    },

    buildDefaultPositions(rackList) {
      return (rackList || []).map((rack, index) => ({
        rackName: rack.name,
        x: (index % LAYOUT_GRID_COL_COUNT) * LAYOUT_GRID_COL_WIDTH,
        y: Math.floor(index / LAYOUT_GRID_COL_COUNT) * LAYOUT_GRID_ROW_HEIGHT
      }))
    },

    serializeLayout() {
      return {
        version: 2,
        activePageId: this.currentPage?.id || '',
        pages: this.layoutPages.map((page) => ({
          id: page.id,
          name: page.name,
          rackPositions: (page.rackPositions || []).map((pos) => ({
            rackName: pos.rackName,
            x: pos.x,
            y: pos.y
          }))
        }))
      }
    },

    // 刷新机架列表后，清理布局中已不存在的机架坐标
    syncLayoutWithRacks() {
      const names = new Set((this.rackList || []).map((rack) => rack.name))
      let changed = false
      const pages = this.layoutPages.map((page) => {
        const positions = (page.rackPositions || []).filter((pos) => names.has(pos.rackName))
        if (positions.length === (page.rackPositions || []).length) {
          return page
        }
        changed = true
        return {
          ...page,
          rackPositions: positions
        }
      })

      if (changed) {
        this.layoutDoc = {
          ...this.layoutDoc,
          pages
        }
      }
    },

    updatePage(pageId, updater) {
      const pages = this.layoutPages.map((page) => (page.id === pageId ? updater(page) : page))
      this.layoutDoc = {
        ...this.layoutDoc,
        pages
      }
    },

    handlePageChange(pageId) {
      if (!pageId || pageId === this.layoutDoc.activePageId) {
        return
      }
      this.layoutDoc = {
        ...this.layoutDoc,
        activePageId: pageId
      }
    },

    addPage() {
      if (!this.layoutLoaded) {
        return
      }
      const usedNames = new Set(this.layoutPages.map((page) => page.name))
      let index = this.layoutPages.length + 1
      let name = `布局${index}`
      while (usedNames.has(name)) {
        index += 1
        name = `布局${index}`
      }
      const id = `page_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
      this.layoutDoc = {
        ...this.layoutDoc,
        activePageId: id,
        pages: [
          ...this.layoutPages,
          {
            id,
            name,
            rackPositions: []
          }
        ]
      }
      this.layoutDirty = true
    },

    openPageModal() {
      if (!this.currentPage) {
        return
      }
      this.pageNameInput = this.currentPage.name || ''
      this.pageModalVisible = true
    },

    submitPageModal() {
      const name = (this.pageNameInput || '').trim()
      if (!name) {
        this.$message.warning(this.$t('cmdb.dcim.layoutPageNameRequired'))
        return
      }
      if (!this.currentPage) {
        return
      }

      const pageId = this.currentPage.id
      if (this.layoutPages.some((page) => page.id !== pageId && page.name === name)) {
        this.$message.warning(this.$t('cmdb.dcim.layoutPageNameDuplicate'))
        return
      }
      this.updatePage(pageId, (page) => ({
        ...page,
        name
      }))

      this.layoutDirty = true
      this.pageModalVisible = false
      this.pageNameInput = ''
    },

    deleteCurrentPage() {
      if (!this.currentPage) {
        return
      }
      if (this.layoutPages.length <= 1) {
        this.$message.warning(this.$t('cmdb.dcim.keepOneLayoutPage'))
        return
      }

      const page = this.currentPage
      this.$confirm({
        title: this.$t('warning'),
        content: `${this.$t('cmdb.dcim.deleteLayoutPageConfirm')} ${page.name}`,
        onOk: () => {
          const pages = this.layoutPages.filter((item) => item.id !== page.id)
          this.layoutDoc = {
            ...this.layoutDoc,
            activePageId: pages[0]?.id || '',
            pages
          }
          this.layoutDirty = true
        }
      })
    },

    handleMoveRack({ rackName, x, y }) {
      if (!this.currentPage) {
        return
      }
      const pageId = this.currentPage.id
      let found = false

      this.updatePage(pageId, (page) => ({
        ...page,
        rackPositions: (page.rackPositions || []).map((pos) => {
          if (pos.rackName !== rackName) {
            return pos
          }
          found = true
          return {
            ...pos,
            x,
            y
          }
        })
      }))

      if (found) {
        this.layoutDirty = true
      }
    },

    handleAddRacks(rackNames) {
      if (!this.currentPage || !rackNames?.length) {
        return
      }
      const existing = this.assignedRackNames
      const names = rackNames.filter((name) => name && !existing.has(name))
      if (!names.length) {
        return
      }

      const pageId = this.currentPage.id
      const positions = this.currentPage.rackPositions || []
      let startY = 0
      if (positions.length) {
        const maxY = Math.max(...positions.map((pos) => Number(pos.y) || 0))
        startY = maxY + LAYOUT_GRID_ROW_HEIGHT
      }

      const newPositions = names.map((rackName, index) => ({
        rackName,
        x: (index % LAYOUT_GRID_COL_COUNT) * LAYOUT_GRID_COL_WIDTH,
        y: startY + Math.floor(index / LAYOUT_GRID_COL_COUNT) * LAYOUT_GRID_ROW_HEIGHT
      }))

      this.updatePage(pageId, (page) => ({
        ...page,
        rackPositions: [
          ...(page.rackPositions || []),
          ...newPositions
        ]
      }))
      this.layoutDirty = true
    },

    handleRemoveRack(rackName) {
      if (!this.currentPage) {
        return
      }
      const page = this.currentPage
      const positions = page.rackPositions || []
      const nextPositions = positions.filter((pos) => pos.rackName !== rackName)
      if (nextPositions.length === positions.length) {
        return
      }

      this.updatePage(page.id, (item) => ({
        ...item,
        rackPositions: nextPositions
      }))
      this.layoutDirty = true
    },

    async saveLayoutData() {
      if (!this.roomId || this.layoutSaving) {
        return
      }
      this.layoutSaving = true
      try {
        const res = await saveLayout({
          layoutName: this.roomId,
          layoutData: this.serializeLayout()
        })
        if (res?.success) {
          this.layoutDirty = false
          this.$message.success(this.$t('cmdb.dcim.saveLayoutSuccess'))
        } else {
          this.$message.error(this.$t('cmdb.dcim.saveLayoutFailed'))
        }
      } catch (error) {
        console.log('save layout fail', error)
        this.$message.error(this.$t('cmdb.dcim.saveLayoutFailed'))
      } finally {
        this.layoutSaving = false
      }
    },

    handleChangeLayout(value) {
      if (value === 'front') {
        this.openFrontBoard()
        return
      }

      if (this.currentLayout !== value) {
        this.currentLayout = value
      }
    },

    addRack() {
      this.$emit('openForm', {
        dcimType: DCIM_TYPE.RACK,
        parentId: this.roomId
      })
    },

    openFrontBoard() {
      this.frontBoardVisible = true
    },

    open3D() {
      if (!this.dcim3dModel) return
      const { href } = this.$router.resolve({
        name: 'cmdb_dcim3d_view',
        query: { roomId: this.roomId }
      })
      // 新标签页打开；固定 target 名，重复点击复用同一个标签页
      window.open(href, 'cmdb_dcim3d')
    },

    openRackDetail(data) {
      this.$refs.rackDetailRef.open(data?._id ?? data)
    }
  }
}
</script>

<style lang="less" scoped>
.dcim-main {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;

  &-null {
    width: 100%;
    padding-top: 95px;
    text-align: center;

    &-img {
      height: 200px;
    }

    &-tip {
      font-size: 14px;
      font-weight: 400;
      color: #86909C;
    }

    &-tip2 {
      font-size: 14px;
      font-weight: 400;
      color: #2F54EB;
    }
  }

  &-filter {
    display: flex;
    align-items: center;
  }

  &-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-shrink: 0;
    margin-top: 20px;

    &-select {
      width: 180px;
      margin-left: 12px;
      flex-shrink: 0;
    }

    &-pageBtn {
      padding: 0 4px;
      height: 32px;
      flex-shrink: 0;
    }

    &-right {
      display: flex;
      align-items: center;
      column-gap: 21px;
    }
  }

  &-layout {
    display: flex;
    align-items: center;
    height: 32px;
    border: solid 1px #E4E7ED;

    &-item {
      height: 100%;
      width: 32px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 16px;
      cursor: pointer;

      &:not(:last-child) {
        border-right: solid 1px #E4E7ED;
      }

      &-active {
        color: #2F54EB;
        background-color: #F0F5FF;
      }

      &:hover {
        color: #2F54EB;
      }
    }
  }

  .rack-wrap {
    margin-top: 22px;
    margin-bottom: 22px;
    height: 100%;
    overflow: auto;
  }
}
</style>

<style lang="less">
// 前视图总览弹窗：尽量铺满，并整体上移（ant modal 默认 top: 100px，会显得偏下）
.dcim-front-board-modal {
  .ant-modal {
    top: 18px;
    padding-bottom: 0;
  }

  // 右侧与底部滚动条加粗加显眼（默认细灰条在缩放页面里几乎看不见）
  .ant-modal-body {
    scrollbar-width: auto;
    scrollbar-color: #B4BBC6 #EEF0F3;
    overscroll-behavior: contain;

    &::-webkit-scrollbar {
      width: 16px;
      height: 16px;
    }

    &::-webkit-scrollbar-track {
      background: #EEF0F3;
      border-radius: 8px;
    }

    &::-webkit-scrollbar-thumb {
      background-color: #B4BBC6;
      border: 3px solid #EEF0F3;
      border-radius: 8px;

      &:hover {
        background-color: #8F98A6;
      }
    }

    &::-webkit-scrollbar-corner {
      background: #EEF0F3;
    }
  }
}
</style>
