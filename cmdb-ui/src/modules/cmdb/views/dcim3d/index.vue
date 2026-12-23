<template>
  <div class="dcim3d">
    <iframe
      v-if="model"
      ref="iframeRef"
      class="dcim3d-frame"
      :src="iframeSrc"
      frameborder="0"
      @load="handleIframeLoad"
    ></iframe>

    <div v-if="pageLoading" class="dcim3d-mask">
      <a-spin />
      <span class="dcim3d-mask-text">正在加载机房 3D 视图…</span>
    </div>

    <div v-else-if="pageError" class="dcim3d-mask">
      <div class="dcim3d-error">
        <div class="dcim3d-error-title">{{ pageError }}</div>
        <a-button type="primary" @click="goBack">
          返回数据中心
        </a-button>
      </div>
    </div>

    <RackDetail
      v-if="rackCITYpe.id"
      ref="rackDetailRef"
      readonly
      :roomId="selectedRoomId"
      :rackCITYpe="rackCITYpe"
      :rackList="rackList"
      @close="handleDrawerClose"
    />
  </div>
</template>

<script>
import { getDCIMTreeView, getDCIMRacks } from '@/modules/cmdb/api/dcim.js'
import { getCIType } from '@/modules/cmdb/api/CIType.js'
import { DCIM_CITYPE_NAME } from '../dcim/constants.js'
import RackDetail from '../dcim/components/rackDetail/index.vue'
import { findModelByRoomName } from './models.js'

export default {
  name: 'DCIM3D',
  components: {
    RackDetail
  },
  data() {
    return {
      pageLoading: true,
      pageError: '',
      model: null,

      rackCITYpe: {},
      // 合并该模型下所有机房节点（机房2-1/2-2/2-3 等）的机架
      rackList: [],
      // 模型 rack_key → { ciId, comments }
      rackKeyMap: {},

      selectedRackId: 0,
      selectedRoomId: ''
    }
  },
  computed: {
    iframeSrc() {
      if (!this.model) return ''
      const base = process.env.BASE_URL || '/'
      const prefix = base.endsWith('/') ? base : `${base}/`
      return `${prefix}${this.model.file}?embed=1`
    }
  },
  provide() {
    // RackDetail 依赖这两个注入，这里给只读空实现
    return {
      getTreeData: () => {},
      getRackList: () => {}
    }
  },
  async mounted() {
    window.addEventListener('message', this.handleMessage)
    await this.init()
  },
  beforeDestroy() {
    window.removeEventListener('message', this.handleMessage)
  },
  methods: {
    async init() {
      this.pageLoading = true
      this.pageError = ''
      try {
        const roomId = this.$route.query.roomId
        const res = await getDCIMTreeView()
        const rooms = this.flattenRooms((res && res.result) || [])

        const entry = rooms.find((item) => String(item._id) === String(roomId))
        const model = entry ? findModelByRoomName(entry.name) : null
        if (!model) {
          this.pageError = '当前机房暂未配置 3D 模型'
          return
        }

        const modelRooms = rooms
          .filter((item) => model.roomNames.includes(item.name))
          .map((item) => ({ id: item._id, name: item.name }))
        if (!modelRooms.length) {
          this.pageError = `未在数据中心树中找到模型对应的机房（${model.roomNames.join('、')}）`
          return
        }

        await Promise.all([
          this.loadRackCITYpe(),
          this.loadRacks(model, modelRooms)
        ])

        this.model = model
        document.title = `${model.title} - 3D视图`
        // iframe 渲染后再加载一遍，避免 ready 消息先于首轮推送丢失
        this.$nextTick(() => this.pushRacksToIframe())
      } catch (error) {
        console.error('[dcim3d] init fail', error)
        this.pageError = '机房 3D 视图加载失败，请稍后重试'
      } finally {
        this.pageLoading = false
      }
    },

    flattenRooms(treeData) {
      const list = []
      const walk = (nodes) => {
        (nodes || []).forEach((node) => {
          if (node.ci_type === DCIM_CITYPE_NAME.SERVER_ROOM) {
            list.push(node)
          }
          if (node.children && node.children.length) walk(node.children)
        })
      }
      walk(treeData)
      return list
    },

    async loadRackCITYpe() {
      const res = await getCIType(DCIM_CITYPE_NAME.RACK)
      this.rackCITYpe = (res && res.ci_types && res.ci_types[0]) || {}
    },

    async loadRacks(model, rooms) {
      const results = await Promise.all(rooms.map(async (room) => {
        try {
          const res = await getDCIMRacks(room.id)
          return { room, list: (res && res.result) || [] }
        } catch (error) {
          console.error(`[dcim3d] load racks fail: room ${room.name}(${room.id})`, error)
          return { room, list: [] }
        }
      }))

      const rackList = []
      const rackKeyMap = {}
      let total = 0
      let skipped = 0

      results.forEach(({ room, list }) => {
        list.forEach((ci) => {
          total += 1
          const key = model.rackKey(ci.name)
          if (!key) {
            // 空调、柱子等非机架条目，不参与模型联动
            skipped += 1
            return
          }
          const item = Object.assign({}, ci, { _roomId: room.id })
          rackList.push(item)
          if (rackKeyMap[key]) {
            console.warn(`[dcim3d] 机架映射重复：${key} 同时命中 ${rackKeyMap[key].ciId} 与 ${ci._id}`)
          }
          rackKeyMap[key] = {
            ciId: ci._id,
            comments: ci.comments || ''
          }
        })
      })

      this.rackList = rackList
      this.rackKeyMap = rackKeyMap
      console.info(
        `[dcim3d] ${rooms.map((r) => r.name).join('/')}：CMDB 条目 ${total} 条，匹配 3D 模型机架 ${rackList.length} 台，忽略非机架 ${skipped} 条`
      )
      this.pushRacksToIframe()
    },

    pushRacksToIframe() {
      const win = this.iframeWindow()
      if (!win) return
      const racks = Object.keys(this.rackKeyMap).map((key) => ({
        key,
        comments: String(this.rackKeyMap[key].comments || '').trim()
      }))
      win.postMessage({
        source: 'cmdb-dcim3d',
        type: 'sync-racks',
        racks
      }, this.iframeOrigin())
    },

    iframeOrigin() {
      return window.location.origin && window.location.origin !== 'null' ? window.location.origin : '*'
    },

    handleIframeLoad() {
      // iframe 里 react 重建或刷新后，等它发 ready 再同步；这里不主动推送
    },

    handleMessage(ev) {
      const data = ev.data
      if (!data || data.source !== 'dcim3d') return
      const win = this.iframeWindow()
      if (win && ev.source !== win) return
      if (data.type === 'ready') {
        this.pushRacksToIframe()
      } else if (data.type === 'rack-click') {
        this.openRackByKey(data.rackKey)
      } else if (data.type === 'selection-clear') {
        this.closeRackDrawer()
      }
    },

    openRackByKey(rackKey) {
      const mapped = this.rackKeyMap[rackKey]
      if (!mapped) return
      const rack = this.rackList.find((item) => item._id === mapped.ciId)
      if (!rack) return
      // 只读抽屉里编辑/删除已隐藏，但 roomId 仍传机架实际所属机房，保持语义正确
      // RackDetail 的 roomId prop 是 String，机房 id 是数字，这里统一下转字符串
      this.selectedRoomId = String(rack._roomId)
      this.selectedRackId = rack._id
      this.$nextTick(() => {
        if (this.$refs.rackDetailRef) this.$refs.rackDetailRef.open(rack._id)
      })
    },

    iframeWindow() {
      return this.$refs.iframeRef ? this.$refs.iframeRef.contentWindow : null
    },

    closeRackDrawer() {
      if (this.$refs.rackDetailRef) this.$refs.rackDetailRef.close()
    },

    handleDrawerClose() {
      this.selectedRackId = 0
      // 抽屉关闭后同步清掉 3D 里的选中框
      const win = this.iframeWindow()
      if (win) {
        win.postMessage({
          source: 'cmdb-dcim3d',
          type: 'clear-selection'
        }, this.iframeOrigin())
      }
    },

    goBack() {
      window.close()
      // 非脚本打开的标签页无法 close，退回数据中心页
      setTimeout(() => {
        if (!window.closed) {
          this.$router.replace('/cmdb/dcim')
        }
      }, 150)
    }
  }
}
</script>

<style lang="less" scoped>
.dcim3d {
  position: fixed;
  inset: 0;
  z-index: 1000;
  background: #0a0d13;
  overflow: hidden;

  &-frame {
    display: block;
    width: 100%;
    height: 100%;
    border: 0;
  }

  &-mask {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;
    background: #0a0d13;
    color: #8d9bb0;
    z-index: 1;
  }

  &-mask-text {
    font-size: 13px;
    letter-spacing: 1px;
  }

  &-error {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 16px;
    padding: 24px 32px;
    border: 1px solid rgba(120, 150, 190, 0.22);
    border-radius: 12px;
    background: rgba(18, 23, 32, 0.8);
  }

  &-error-title {
    font-size: 14px;
    color: #e8eef7;
  }
}
</style>
