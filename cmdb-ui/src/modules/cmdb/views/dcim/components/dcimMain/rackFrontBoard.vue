<template>
  <div ref="boardRef" class="rack-board">
    <div v-if="loading" class="rack-board-loading">
      <a-spin size="small" />
      <span class="rack-board-loading-text">{{ $t('cmdb.dcim.loadingRackDevice') }}</span>
    </div>

    <div v-if="!rackList.length" class="rack-board-null">
      <img class="rack-board-null-img" :src="require(`@/assets/data_empty.png`)">
      <div class="rack-board-null-text">{{ $t('noData') }}</div>
    </div>

    <!-- 按机架布局坐标摆放，保持与机房网格视图一致的排/列关系 -->
    <div
      v-else
      class="rack-board-layout"
      :style="layoutStyle"
    >
      <div
        v-for="cell in boardCells"
        :key="cell.rack._id"
        class="rack-board-card"
        :style="getCellStyle(cell)"
      >
        <div class="rack-board-card-header" @click="openRackDetail(cell.rack)">
          <div class="rack-board-card-name">
            <a-tooltip :title="cell.rack.name">
              <span class="rack-board-card-name-text">{{ cell.rack.name }}</span>
            </a-tooltip>
          </div>
          <div class="rack-board-card-meta">
            <span :title="$t('cmdb.dcim.usedUnitCount')">{{ getRackUsedU(cell.rack) }}U</span>
            <span class="rack-board-card-meta-divider">|</span>
            <span :title="$t('cmdb.dcim.totalPower')">{{ getRackPower(cell.rack) }}</span>
            <a-icon
              v-if="cell.rack.u_slot_abnormal"
              type="warning"
              theme="filled"
              class="rack-board-card-meta-abnormal"
            />
          </div>
        </div>

        <div class="rack-board-card-body">
          <RackUnitView
            v-if="rackUnitMap[cell.rack._id]"
            viewType="front"
            readonly
            denseHeader
            hideTitle
            :unitHeight="unitHeight"
            :rackWidth="rackWidth"
            :deviceImageWidth="deviceImageWidth"
            :nameFontSize="nameFontSize"
            :nameColWidth="getNameColWidth(cell.rack)"
            :powerColWidth="getPowerColWidth(cell.rack)"
            :powerFontSize="powerFontSize"
            :unitList="rackUnitMap[cell.rack._id].unitList"
            :countList="rackUnitMap[cell.rack._id].countList"
            :rackId="cell.rack._id"
            @openDeviceDetail="openDeviceDetail"
          />

          <div
            v-else
            class="rack-board-card-placeholder"
            :style="{ height: getPlaceholderHeight(cell.rack) + 'px' }"
          />
        </div>
      </div>
    </div>

    <CIDetailDrawer ref="ciDetailRef" :typeId="deviceCITypeId" />
  </div>
</template>

<script>
import { getRoomRackDevices, loadLayout } from '@/modules/cmdb/api/dcim'
import { getCITypeChildren } from '@/modules/cmdb/api/CITypeRelation'
import { buildRackUnitList, getDeviceTotalPower } from '../../utils/rackDevice.js'
import { excludeOfflineCIs } from '../../../../utils/offline'

import RackUnitView from '../rackDetail/rackView/rackUnitView.vue'
import CIDetailDrawer from '@/modules/cmdb/views/ci/modules/ciDetailDrawer.vue'

// 尺寸按机架详情的 50% 换算，与浏览器整体缩放 50% 时的观感一致
const UNIT_HEIGHT = 9
const RACK_WIDTH = 89
const DEVICE_IMAGE_WIDTH = 73
const NAME_FONT_SIZE = 9
// 名字列 + 功率列必须塞进现有卡片宽度（214 - 边框 2 - 左右内边距 14 = 198），
// 所以功率列是从名字列里让出来的，没有加宽卡片
const NAME_COL_WIDTH = 70
const POWER_COL_WIDTH = 36
const POWER_FONT_SIZE = 8
// 校验：机架 89 + 名字列 70 + 分割线 1 + 功率列 36 = 196 ≤ 198
const CARD_WIDTH = 214
const RACK_HEADER_HEIGHT = 12
const RACK_FOOTER_HEIGHT = 6

// 机房网格视图里单个机架的占位尺寸，用于把 layout 坐标换算成行列
const LAYOUT_CELL_WIDTH = 100
const LAYOUT_CELL_HEIGHT = 120

export default {
  name: 'RackFrontBoard',
  components: {
    RackUnitView,
    CIDetailDrawer
  },
  props: {
    roomId: {
      type: String,
      default: ''
    },
    // 总览不参与搜索/类型筛选，始终展示机房全量机架
    rackList: {
      type: Array,
      default: () => []
    },
    rackCITYpe: {
      type: Object,
      default: () => {}
    }
  },
  data() {
    return {
      unitHeight: UNIT_HEIGHT,
      rackWidth: RACK_WIDTH,
      deviceImageWidth: DEVICE_IMAGE_WIDTH,
      nameFontSize: NAME_FONT_SIZE,
      nameColWidth: NAME_COL_WIDTH,
      powerColWidth: POWER_COL_WIDTH,
      powerFontSize: POWER_FONT_SIZE,
      cardWidth: CARD_WIDTH,

      CITypeRelations: [],
      rackUnitMap: {},
      // 机架 id -> { usedU, totalPower }，用于卡片头部的已占用 U 数与总功率
      rackStats: {},
      // 机架名称 -> { x, y }，来自机房布局（layoutData.rackPositions）
      rackPositions: {},
      loading: false,
      fallbackColCount: 4,
      loadToken: 0,
      deviceCITypeId: 0
    }
  },
  computed: {
    // 每个机架算出行/列，列行都做「名次压缩」，避免坐标跳跃产生大片空白，
    // 同时保留谁在谁左边、谁和谁同一排的相对关系
    boardCells() {
      const list = this.rackList || []
      if (!list.length) {
        return []
      }

      const withPos = []
      const withoutPos = []

      list.forEach((rack) => {
        const pos = this.rackPositions[rack.name]
        const x = Number(pos?.x)
        const y = Number(pos?.y)

        if (Number.isFinite(x) && Number.isFinite(y)) {
          withPos.push({
            rack,
            col: Math.round(x / LAYOUT_CELL_WIDTH),
            row: Math.round(y / LAYOUT_CELL_HEIGHT)
          })
        } else {
          withoutPos.push(rack)
        }
      })

      // 没有布局数据时，按顺序均匀排布
      if (!withPos.length) {
        const cols = Math.max(1, this.fallbackColCount)
        return list.map((rack, index) => ({
          rack,
          col: index % cols,
          row: Math.floor(index / cols)
        }))
      }

      const colRank = this.buildRank(withPos.map((item) => item.col))
      const rowRank = this.buildRank(withPos.map((item) => item.row))

      const cells = withPos.map((item) => ({
        rack: item.rack,
        col: colRank.map[item.col],
        row: rowRank.map[item.row]
      }))

      // 有坐标的机架之后新加、还没保存过布局的，补到最后一排
      let extraRow = rowRank.size
      let extraCol = 0
      const cols = Math.max(1, this.fallbackColCount)

      withoutPos.forEach((rack) => {
        cells.push({ rack, col: extraCol, row: extraRow })
        extraCol += 1
        if (extraCol >= cols) {
          extraCol = 0
          extraRow += 1
        }
      })

      return cells
    },

    boardColCount() {
      if (!this.boardCells.length) {
        return 1
      }

      return Math.max(...this.boardCells.map((item) => item.col)) + 1
    },

    layoutStyle() {
      return {
        gridTemplateColumns: `repeat(${this.boardColCount}, ${this.cardWidth}px)`
      }
    }
  },
  watch: {
    roomId(roomId, oldRoomId) {
      if (oldRoomId && oldRoomId !== roomId) {
        this.rackPositions = {}
      }
    },
    rackList: {
      immediate: true,
      handler(list) {
        this.initData(list)
      }
    }
  },
  mounted() {
    window.addEventListener('resize', this.updateFallbackColCount)
    this.$nextTick(this.updateFallbackColCount)
  },
  beforeDestroy() {
    window.removeEventListener('resize', this.updateFallbackColCount)
    this.loadToken += 1
  },
  methods: {
    // gridColumn / gridRow 必须给字符串，直接给数字会被 Vue 补成 px 导致定位失效
    getCellStyle(cell) {
      return {
        gridColumn: String(cell.col + 1),
        gridRow: String(cell.row + 1)
      }
    },

    updateFallbackColCount() {
      const width = this.$refs.boardRef?.clientWidth || 0
      if (!width) {
        return
      }

      const count = Math.max(1, Math.floor(width / this.cardWidth))
      if (count !== this.fallbackColCount) {
        this.fallbackColCount = count
      }
    },

    // 把坐标值映射成 0..n-1 的名次，坐标相同时名次相同
    buildRank(values) {
      const unique = Array.from(new Set(values)).sort((a, b) => a - b)
      const map = {}
      unique.forEach((value, index) => {
        map[value] = index
      })

      return { size: unique.length, map }
    },

    getCountList(uCount) {
      return Array.from({ length: uCount }, (_, index) => uCount - index)
    },

    getPlaceholderHeight(rack) {
      const uCount = Number(rack.u_count) || 0
      return RACK_HEADER_HEIGHT + RACK_FOOTER_HEIGHT + uCount * this.unitHeight
    },

    async initData(list) {
      if (!list.length) {
        this.rackUnitMap = {}
        this.rackStats = {}
        return
      }

      const token = this.loadToken + 1
      this.loadToken = token

      this.loading = true
      this.initPlaceholder(list)
      this.$nextTick(this.updateFallbackColCount)

      try {
        // 先拿布局坐标，保证首帧就是正确的位置
        await this.loadRackLayout()
        if (token !== this.loadToken) {
          return
        }

        if (!this.CITypeRelations.length && this.rackCITYpe?.id) {
          const CITypeRes = await getCITypeChildren(this.rackCITYpe.id)
          this.CITypeRelations = CITypeRes?.children || []
        }

        if (token !== this.loadToken) {
          return
        }

        // 一次请求拿回机房内所有机架的设备，避免按机架逐个查询关系
        const res = await getRoomRackDevices(this.roomId)
        if (token !== this.loadToken) {
          return
        }

        this.applyRackDevices(res?.result || {}, list)
      } catch (error) {
        console.log('rack front board load fail', error)
      } finally {
        if (token === this.loadToken) {
          this.loading = false
        }
      }
    },

    async loadRackLayout() {
      if (!this.roomId) {
        this.rackPositions = {}
        return
      }

      try {
        const res = await loadLayout({ layoutName: this.roomId })
        const positions = res?.layout?.layoutData?.rackPositions || []
        const map = {}

        positions.forEach((item) => {
          if (item?.rackName) {
            map[item.rackName] = { x: Number(item.x) || 0, y: Number(item.y) || 0 }
          }
        })

        this.rackPositions = map
      } catch (error) {
        console.log('load rack layout fail', error)
        this.rackPositions = {}
      }
    },

    // 先铺出所有机架的空轮廓，避免首屏长时间空白
    initPlaceholder(list) {
      const map = {}
      list.forEach((rack) => {
        const uCount = Number(rack.u_count) || 0
        map[rack._id] = {
          unitList: Array.from({ length: uCount }, (_, index) => ({
            type: 'gap',
            unitCount: 1,
            key: `${rack._id}-gap-${index}`
          })),
          countList: this.getCountList(uCount)
        }
      })
      this.rackUnitMap = map
    },

    applyRackDevices(rackDeviceMap, list) {
      const map = {}
      const stats = {}

      list.forEach((rack) => {
        const deviceList = (rackDeviceMap[rack._id] || [])
          .slice()
          .sort((a, b) => (a.u_start || 0) - (b.u_start || 0))

        // 已下线设备不占 U 位、不计功率，只按在架设备计算
        const activeDeviceList = excludeOfflineCIs(deviceList)

        const { unitList, countList } = buildRackUnitList({
          rackData: rack,
          deviceList,
          CITypeRelations: this.CITypeRelations
        })

        map[rack._id] = { unitList, countList }

        // 已占用 U 数按实际渲染出来的设备块累加（离线设备不进 unitList，异常 U 位已合并）
        const usedU = unitList.reduce(
          (acc, cur) => acc + (cur.type === 'device' ? cur.unitCount : 0),
          0
        )

        // 总功率只累加在架设备（含被合并进异常 U 位的设备）
        const totalPower = activeDeviceList.reduce((acc, cur) => acc + getDeviceTotalPower(cur), 0)

        stats[rack._id] = { usedU, totalPower }
      })

      this.rackUnitMap = map
      this.rackStats = stats
    },

    getRackUsedU(rack) {
      const stats = this.rackStats[rack._id]
      if (stats) {
        return stats.usedU
      }

      // 设备还没加载完时用机架自身的已占用 U 数兜底
      return rack.u_used_count || 0
    },

    getRackPower(rack) {
      const stats = this.rackStats[rack._id]
      if (!stats || !stats.totalPower) {
        return '-'
      }

      return `${Math.round(stats.totalPower)}W`
    },

    // 整架都没有功率数据时，功率列宽度传 0，分割竖线与空列一并去掉
    getPowerColWidth(rack) {
      const stats = this.rackStats[rack._id]
      if (!stats || !stats.totalPower) {
        return 0
      }

      return this.powerColWidth
    },

    // 没有功率列时，把让出去的那部分宽度还回名字列，设备名不再被无谓截断
    getNameColWidth(rack) {
      if (this.getPowerColWidth(rack)) {
        return this.nameColWidth
      }

      return this.nameColWidth + this.powerColWidth + 1
    },

    openRackDetail(rack) {
      this.$emit('openRackDetail', rack._id)
    },

    openDeviceDetail(deviceData) {
      this.deviceCITypeId = deviceData?._type

      this.$nextTick(() => {
        this.$refs.ciDetailRef.create(deviceData._id)
      })
    }
  }
}
</script>

<style lang="less" scoped>
.rack-board {
  position: relative;
  width: 100%;
  padding: 4px 0 12px;
  box-sizing: border-box;

  &-loading {
    position: absolute;
    top: 2px;
    right: 8px;
    z-index: 5;
    display: flex;
    align-items: center;
    column-gap: 6px;

    &-text {
      font-size: 12px;
      color: #86909C;
    }
  }

  &-null {
    padding-top: 100px;
    text-align: center;

    &-img {
      width: 120px;
    }

    &-text {
      margin-top: 10px;
      font-size: 12px;
      color: #86909C;
    }
  }

  &-layout {
    display: grid;
    justify-content: start;
    align-items: start;
    gap: 10px;
    grid-auto-rows: min-content;
  }

  &-card {
    width: 100%;
    background-color: #FFFFFF;
    border: 1px solid #E5E6EB;
    border-radius: 4px;
    padding: 5px 7px 6px;
    box-sizing: border-box;

    &-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      column-gap: 6px;
      padding-bottom: 4px;
      margin-bottom: 4px;
      border-bottom: 1px solid #F2F3F5;
      cursor: pointer;
    }

    &-name {
      min-width: 0;

      &-text {
        font-size: 11px;
        font-weight: 700;
        color: #1D2129;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }

    &-meta {
      display: flex;
      align-items: center;
      column-gap: 3px;
      flex-shrink: 0;
      font-size: 10px;
      color: #4E5969;

      &-divider {
        color: #C9CDD4;
      }

      &-abnormal {
        color: #FF7D00;
      }
    }

    &-body {
      display: flex;
      justify-content: flex-start;
      padding-left: 1px;

      /deep/ .rack-container-main-list-device-name-text {
        font-weight: 400;
      }
    }

    &-placeholder {
      width: var(--device-width, 89px);
      background-color: #F7F8FA;
      border-radius: 2px;
    }

    &:hover {
      border-color: #C3D0EB;
      box-shadow: 0 2px 8px 0 rgba(47, 84, 235, 0.08);
    }
  }
}
</style>
