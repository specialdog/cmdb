<template>
  <div class="rack-grid" :style="containerStyle">
    <div class="rack-grid-toolbar">
      <a-button
        class="rack-grid-toolbar-add"
        :disabled="!unassignedRackList.length"
        @click="openAddRacksModal"
      >
        <a-icon type="plus" />
        {{ $t('cmdb.dcim.addFromUnassigned') }}
        <span v-if="unassignedRackList.length" class="rack-grid-toolbar-add-count">
          {{ unassignedRackList.length }}
        </span>
      </a-button>
      <a-button
        type="primary"
        @click="$emit('save')"
        :loading="isSaving"
        :disabled="!hasUnsavedChanges"
      >
        <a-icon type="save" />{{ $t('cmdb.dcim.saveLayout') }}</a-button>
    </div>
    <!-- 加载状态 -->
    <div v-if="layoutLoading" class="rack-grid-loading">
      <a-spin size="large" />
      <div class="loading-text">{{ $t('cmdb.dcim.loadingLayout') }}</div>
    </div>
    <template v-else-if="rackList.length">
      <vue-draggable-resizable
        v-for="(item, index) in rackList"
        :key="`rack-${item._id || item.name}`"
        :x="getItemPosition(item, index).x"
        :y="getItemPosition(item, index).y"
        :w="100"
        :h="120"
        :snap="true"
        :snap-tolerance="10"
        :grid="[10, 10]"
        :handles="[]"
        :resizable="false"
        class="rack-draggable-wrapper"
        @dragstop="(x, y) => onDragStop(x, y, index)"
      >
        <div class="rack-grid-item">
          <div
            v-if="item.u_slot_abnormal"
            class="rack-grid-item-warning"
          >
            <a-icon
              type="warning"
              theme="filled"
              class="rack-grid-item-warning-icon"
            />
            <span class="rack-grid-item-warning-text">
              {{ $t('cmdb.dcim.unitAbnormal') }}
            </span>
          </div>

          <a-tooltip :title="$t('cmdb.dcim.removeFromPage')">
            <a-icon
              type="close-circle"
              class="rack-grid-item-remove"
              @click.stop="$emit('removeRack', item.name)"
              @mousedown.stop
            />
          </a-tooltip>

          <div class="rack-grid-item-header">
            <a-tooltip :title="item.name">
              <div class="rack-grid-item-name">
                {{ item.name }}
              </div>
            </a-tooltip>
            <div class="rack-grid-item-store">
              {{ `${item.u_count || 0}U` }}
            </div>
          </div>

          <!-- 如果是空调或柱子，显示名称文字 -->
          <div
            v-if="item.name.includes('空调') || item.name.includes('柱子')"
            class="rack-grid-item-text"
          >
            {{ item.name.replace(/\d+$/, '') }}
          </div>

          <!-- 否则显示机柜图片 -->
          <img
            v-else
            class="rack-grid-item-img"
            :src="require(`@/modules/cmdb/assets/dcim/rack.png`)"
          />

          <div v-if="!item.name.includes('空调') && !item.name.includes('柱子')" class="rack-grid-item-data">
            <ops-icon
              type="a-veops-device2"
              class="rack-grid-item-data-icon"
            />
            <span class="rack-grid-item-data-value">
              {{ item.u_used_count }}/{{ item.u_count }}
            </span>

            <div class="rack-grid-item-data-progress">
              <div
                class="rack-grid-item-data-progress-line"
                :style="{
                  width: item.u_used_ratio + '%'
                }"
              ></div>
              <div
                class="rack-grid-item-data-progress-end"
                :style="{
                  left: item.u_used_ratio + '%'
                }"
              ></div>
            </div>
          </div>

          <a
            class="rack-grid-item-btn"
            @click="openRackDetail(item)"
          >
            <span class="rack-grid-item-btn-text">{{ $t('cmdb.dcim.viewDetail') }}</span>
            <a-icon type="right" class="rack-grid-item-btn-icon" />
          </a>
        </div>
      </vue-draggable-resizable>
    </template>

    <div v-else class="rack-grid-empty">
      <img class="rack-grid-empty-img" :src="require(`@/assets/data_empty.png`)">
      <div class="rack-grid-empty-text">{{ $t('cmdb.dcim.emptyLayoutPageTip') }}</div>
      <a-button
        v-if="unassignedRackList.length"
        type="primary"
        @click="openAddRacksModal"
      >
        <a-icon type="plus" />
        {{ $t('cmdb.dcim.addFromUnassigned') }}
      </a-button>
    </div>

    <a-modal
      v-model="addRackModalVisible"
      :title="$t('cmdb.dcim.addRacksModalTitle')"
      :width="480"
      :bodyStyle="{ paddingTop: '8px' }"
      @cancel="closeAddRacksModal"
    >
      <a-input-search
        v-model="modalSearchValue"
        :placeholder="$t('cmdb.dcim.searchUnassignedRack')"
        allowClear
      />
      <div class="rack-grid-add-list">
        <div
          v-for="rack in filteredUnassignedRacks"
          :key="rack._id || rack.name"
          class="rack-grid-add-item"
          :class="{ 'rack-grid-add-item-active': selectedRackNames.includes(rack.name) }"
          @click="toggleRackName(rack.name)"
        >
          <a-checkbox
            :checked="selectedRackNames.includes(rack.name)"
            @click.stop
            @change="toggleRackName(rack.name)"
          />
          <span class="rack-grid-add-item-name" :title="rack.name">{{ rack.name }}</span>
          <span class="rack-grid-add-item-meta">{{ rack.u_count || 0 }}U</span>
        </div>
        <div v-if="!filteredUnassignedRacks.length" class="rack-grid-add-empty">
          {{ $t('cmdb.dcim.noUnassignedRack') }}
        </div>
      </div>
      <template slot="footer">
        <a-button @click="closeAddRacksModal">{{ $t('cancel') }}</a-button>
        <a-button
          type="primary"
          :disabled="!selectedRackNames.length"
          @click="confirmAddRacks"
        >
          {{ $t('cmdb.dcim.confirmAddRacks') }}{{ selectedRackNames.length ? ` (${selectedRackNames.length})` : '' }}
        </a-button>
      </template>
    </a-modal>
  </div>
</template>

<script>
import VueDraggableResizable from 'vue-draggable-resizable'

export default {
  name: 'RackGrid',
  components: {
    VueDraggableResizable
  },
  props: {
    roomId: {
      type: String,
      default: ''
    },
    rackList: {
      type: Array,
      default: () => []
    },
    // 当前布局页的坐标列表：[{ rackName, x, y }]
    positions: {
      type: Array,
      default: () => []
    },
    // 未归属任何布局页的机架
    unassignedRackList: {
      type: Array,
      default: () => []
    },
    hasUnsavedChanges: {
      type: Boolean,
      default: false
    },
    isSaving: {
      type: Boolean,
      default: false
    },
    layoutLoading: {
      type: Boolean,
      default: false
    }
  },
  data() {
    return {
      itemsPerRow: 8,
      addRackModalVisible: false,
      modalSearchValue: '',
      selectedRackNames: []
    }
  },
  computed: {
    positionMap() {
      const map = {}
      ;(this.positions || []).forEach((item) => {
        if (item?.rackName) {
          map[item.rackName] = {
            x: Number(item.x) || 0,
            y: Number(item.y) || 0
          }
        }
      })
      return map
    },

    filteredUnassignedRacks() {
      const keyword = (this.modalSearchValue || '').trim().toLowerCase()
      if (!keyword) {
        return this.unassignedRackList || []
      }
      return (this.unassignedRackList || []).filter((rack) => (rack.name || '').toLowerCase().includes(keyword))
    },

    containerStyle() {
      if (!this.rackList.length) {
        return {
          minHeight: '400px',
          width: '100%'
        }
      }

      // 计算所有rack的边界
      let maxX = 0
      let maxY = 0

      this.rackList.forEach((item, index) => {
        const position = this.getItemPosition(item, index)
        maxX = Math.max(maxX, position.x + 100)
        maxY = Math.max(maxY, position.y + 120)
      })

      // 如果没有自定义位置，使用默认网格布局计算
      if (maxX === 0 && maxY === 0) {
        const rows = Math.ceil(this.rackList.length / this.itemsPerRow)
        maxX = this.itemsPerRow * 100
        maxY = rows * 120
      }

      // 放大到1.2倍，添加边距
      const containerWidth = Math.max(maxX * 1.2, 800)
      const containerHeight = Math.max(maxY * 1.2, 400)

      return {
        width: `${containerWidth}px`,
        height: `${containerHeight}px`,
        minHeight: '400px',
        position: 'relative',
        overflow: 'hidden'
      }
    }
  },
  methods: {
    getDefaultPosition(index) {
      const x = (index % this.itemsPerRow) * 100
      const y = Math.floor(index / this.itemsPerRow) * 120
      return { x, y }
    },

    getItemPosition(item, index) {
      const position = this.positionMap[item.name] || this.getDefaultPosition(index)
      // 确保位置总是对齐到网格
      return {
        x: Math.round(position.x / 10) * 10,
        y: Math.round(position.y / 10) * 10
      }
    },

    onDragStop(x, y, index) {
      // 拖拽结束时强制对齐到网格
      const alignedX = Math.round(x / 10) * 10
      const alignedY = Math.round(y / 10) * 10
      const item = this.rackList[index]
      if (!item) {
        return
      }
      this.$emit('moveRack', {
        rackName: item.name,
        x: alignedX,
        y: alignedY
      })
    },

    openAddRacksModal() {
      this.modalSearchValue = ''
      this.selectedRackNames = []
      this.addRackModalVisible = true
    },

    closeAddRacksModal() {
      this.addRackModalVisible = false
      this.modalSearchValue = ''
      this.selectedRackNames = []
    },

    toggleRackName(name) {
      const index = this.selectedRackNames.indexOf(name)
      if (index > -1) {
        this.selectedRackNames.splice(index, 1)
      } else {
        this.selectedRackNames.push(name)
      }
    },

    confirmAddRacks() {
      if (!this.selectedRackNames.length) {
        return
      }
      this.$emit('addRacks', this.selectedRackNames.slice())
      this.closeAddRacksModal()
    },

    openRackDetail(data) {
      this.$emit('openRackDetail', data)
    }
  }
}
</script>

<style lang="less" scoped>
// 导入vue-draggable-resizable的CSS
@import '~vue-draggable-resizable/dist/VueDraggableResizable.css';

.rack-grid-toolbar {
  position: absolute;
  top: 10px;
  right: 10px;
  z-index: 100;
  display: flex;
  align-items: center;
  gap: 12px;

  &-add-count {
    margin-left: 4px;
    padding: 0 6px;
    border-radius: 9px;
    background: #F0F5FF;
    color: #2F54EB;
    font-size: 12px;
    line-height: 18px;
  }
}

.unsaved-indicator {
  font-size: 12px;
  color: #ff4d4f;
}

.rack-grid {
  display: block;
  position: relative;
  overflow: auto;
  padding: 20px;
  background: #f5f5f5;

  // 添加网格背景辅助线
  background-image:
    linear-gradient(rgba(0,0,0,.1) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0,0,0,.1) 1px, transparent 1px);
  background-size: 20px 20px;

  .rack-draggable-wrapper {
    // 确保拖拽元素有合适的层级
    z-index: 1;

    &:hover {
      z-index: 10;
    }

    // 拖拽时的样式
    &.dragging {
      z-index: 1000;

      .rack-grid-item {
        box-shadow: 0 8px 25px rgba(0,0,0,0.3);
      }
    }
  }

  &-item {
    width: 102.5px;  // 原尺寸的一半
    height: 109.5px;  // 原尺寸的一半
    flex-shrink: 0;
    background-color: #F9FBFF;
    border-radius: 4px;
    border: 1px solid #888888;
    border-top: 2px solid #aaaaaa;
    border-left: 2px solid #aaaaaa;
    border-right: 2px solid #666666;
    border-bottom: 2px solid #666666;
    overflow: hidden;
    position: relative;
    cursor: move;  // 改为移动光标
    text-align: center;
    transition: all 0.2s ease;
    box-sizing: border-box;

    &-remove {
      position: absolute;
      left: 4px;
      bottom: 3px;
      z-index: 3;
      font-size: 13px;
      color: #86909C;
      opacity: 0;
      cursor: pointer;
      transition: opacity 0.2s, color 0.2s;

      &:hover {
        color: #F53F3F;
      }
    }

    &-warning {
      display: flex;
      align-items: center;
      padding: 1px 3px;  // 缩小padding
      background-color: #FFDEBF;
      border-radius: 2px;
      width: max-content;
      font-size: 10px;  // 缩小字体

      position: absolute;
      top: 15px;  // 调整位置
      left: 50%;
      transform: translateX(-50%);

      &-icon {
        font-size: 10px;  // 缩小图标
        color: #FF7D00;
        margin-right: 1px;
      }

      &-text {
        font-size: 10px;  // 缩小字体
        font-weight: 400;
        color: #FF7D00;
      }

      &::after {
        content: '';
        position: absolute;
        bottom: -3px;  // 调整箭头位置
        left: 50%;
        margin-left: -3px;

        width: 0;
        height: 0;
        border-left: 3px solid transparent;
        border-right: 3px solid transparent;
        border-top: 3px solid #FFDEBF;
      }
    }

    &-header {
      width: 100%;
      height: 12px;  // 缩小高度
      background-color: #8FB9F712;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }

    &-name {
      height: 12px;  // 缩小高度
      line-height: 12px;
      border-bottom-right-radius: 12px;
      padding-left: 4px;  // 缩小padding
      padding-right: 8px;
      background-color: #4E5969;

      font-size: 10px;  // 缩小字体
      font-weight: 700;
      color: #FFFFFF;
      overflow: hidden;
      text-overflow: ellipsis;
      text-wrap: nowrap;
    }

    &-store {
      padding-right: 5px;  // 缩小padding
      font-size: 10px;  // 缩小字体
      font-weight: 400;
      color: #2F54EB;
      margin-left: 6px;
    }

    &-img {
      height: 56px;  // 缩小图片
      margin-top: 8px;
      transition: all 0.2s;
    }

    &-text {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);

      font-size: 24px;
      font-weight: 700;
      color: #4E5969;
      transition: all 0.1s;
      white-space: nowrap;
    }

    &-data {
      margin-top: 8px;  // 缩小间距
      display: flex;
      align-items: center;
      justify-content: center;

      &-icon {
        font-size: 12px;  // 缩小图标
      }

      &-value {
        margin-left: 3px;
        font-size: 10px;  // 缩小字体
        font-weight: 400;
        color: #4E5969;
      }

      &-progress {
        margin-left: 3px;
        width: 48px;  // 缩小进度条
        height: 2px;
        border-radius: 2px;
        background-color: #C3D0EB;
        position: relative;

        &-line {
          height: 2px;
          border-radius: 2px;
          background-color: #7F97FA;
        }

        &-end {
          position: absolute;
          top: 50%;
          margin-top: -6px;
          margin-left: -6px;
          height: 12px;  // 缩小圆点
          width: 12px;
          border-radius: 12px;
          background-color: #3044F112;

          &::after {
            content: '';
            position: absolute;
            z-index: 2;
            top: 50%;
            left: 50%;
            margin-top: -2px;
            margin-left: -2px;
            background-color: #2F54EB;
            width: 4px;  // 缩小内圆
            height: 4px;
            border-radius: 4px;
          }
        }
      }
    }

    &-btn {
      position: absolute;
      right: 8px;  // 调整位置
      bottom: 5px;
      align-items: center;
      display: none;

      &-text {
        margin-right: 1px;
        font-size: 9px;  // 缩小字体
        font-weight: 400;
        color: #2F54EB;
      }

      &-icon {
        font-size: 9px;  // 缩小图标
        color: #2F54EB;
      }
    }

    &:hover {
      background-color: #FFFFFF;
      box-shadow: ~'0px 11px 16px 0px @{primary-color}15';  // 缩小阴影
      z-index: 5;
      border-color: #2F54EB;  // hover时边框变色

      .rack-grid-item-name {
        background-color: #2F54EB;
      }

      .rack-grid-item-img {
        margin-top: 4px;
        height: 64px;  // 缩小hover图片
      }

      .rack-grid-item-text {
        font-size: 28px;  // Hover 时字体变大
      }

      .rack-grid-item-data {
        margin-top: 5px;

        &-icon {
          display: none;
        }

        &-progress {
          width: 56px;  // 缩小hover进度条
        }
      }

      .rack-grid-item-btn {
        display: flex;
      }

      .rack-grid-item-remove {
        opacity: 1;
      }
    }
  }

  &-empty {
    padding-top: 120px;
    text-align: center;
    width: 100%;

    &-img {
      width: 150px;
    }

    &-text {
      margin-top: 12px;
      margin-bottom: 16px;
      font-size: 13px;
      color: #86909C;
    }
  }

  .vdr {
    border: none !important;
  }
}

.rack-grid-loading {
  padding-top: 120px;
  text-align: center;

  .loading-text {
    margin-top: 12px;
    font-size: 13px;
    color: #86909C;
  }
}

.rack-grid-add-list {
  margin-top: 12px;
  max-height: 300px;
  overflow: auto;
  border: 1px solid #F2F3F5;
  border-radius: 4px;
  padding: 4px;
}

.rack-grid-add-item {
  display: flex;
  align-items: center;
  padding: 6px 8px;
  border-radius: 3px;
  cursor: pointer;
  column-gap: 8px;

  &:hover {
    background-color: #F7F8FA;
  }

  &-active {
    background-color: #F0F5FF;
  }

  &-name {
    flex: 1;
    min-width: 0;
    font-size: 13px;
    color: #1D2129;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &-meta {
    flex-shrink: 0;
    font-size: 12px;
    color: #86909C;
  }
}

.rack-grid-add-empty {
  padding: 30px 0;
  text-align: center;
  font-size: 12px;
  color: #86909C;
}
</style>
