<template>
  <div v-if="unitList.length" class="rack-view">
    <div class="rack-view-col">
      <RackUnitView
        viewType="front"
        :countList="countList"
        :unitList="unitList"
        :rackId="rackData._id"
        :networkInterfaceData="networkInterfaceData"
        :readonly="readonly"
        @migrateDevice="migrateDevice"
        @openDeviceForm="openDeviceForm"
        @draggable="handleDraggable"
        @refreshRackAllData="refreshRackAllData"
        @openDeviceDetail="openDeviceDetail"
      />
    </div>

    <div class="rack-view-col">
      <RackUnitView
        viewType="rear"
        :countList="countList"
        :unitList="unitList"
        :rackId="rackData._id"
        :networkInterfaceData="networkInterfaceData"
        :readonly="readonly"
        @migrateDevice="migrateDevice"
        @openDeviceForm="openDeviceForm"
        @draggable="handleDraggable"
        @refreshRackAllData="refreshRackAllData"
        @openDeviceDetail="openDeviceDetail"
      />
    </div>

    <DeviceForm
      ref="deviceFormRef"
      :CITypeRelations="CITypeRelations"
      :rackId="rackData._id"
      @ok="refreshRackAllData"
    />

    <MigrateModal
      ref="migrateModalRef"
      :rackList="rackList"
      @ok="refreshRackAllData"
    />

    <CIDetailDrawer
      ref="CIdetailRef"
      :typeId="deviceCITypeId"
    />
  </div>
</template>

<script>
import { putDevice } from '@/modules/cmdb/api/dcim.js'
import { buildRackUnitList } from '../../../utils/rackDevice.js'

import RackUnitView from './rackUnitView.vue'
import DeviceForm from './deviceForm/index.vue'
import MigrateModal from './migrateModal.vue'
import CIDetailDrawer from '@/modules/cmdb/views/ci/modules/ciDetailDrawer.vue'

export default {
  name: 'RackView',
  components: {
    RackUnitView,
    DeviceForm,
    MigrateModal,
    CIDetailDrawer
  },
  props: {
    CITypeRelations: {
      type: Array,
      default: () => []
    },
    rackData: {
      type: Object,
      default: () => {}
    },
    deviceList: {
      type: Array,
      default: () => []
    },
    rackList: {
      type: Array,
      default: () => []
    },
    networkInterfaceData: {
      type: Object,
      default: () => {}
    },
    readonly: {
      type: Boolean,
      default: false
    }
  },
  data() {
    return {
      unitList: [],
      countList: [],

      deviceAttrList: [],
      deviceCITypeId: 0,
    }
  },
  inject: [
    'getRackList',
    'getDeviceList'
  ],
  provide() {
    return {
      handleSearch: this.refreshRackAllData,
      attrList: () => {
        return this.deviceAttrList
      },
      attributes: () => {
        return {
          attributes: this.deviceAttrList
        }
      }
    }
  },
  watch: {
    deviceList: {
      immediate: true,
      deep: true,
      handler(deviceList) {
        this.initData(deviceList)
      }
    }
  },
  methods: {
    async initData(deviceList) {
      const { unitList, countList } = buildRackUnitList({
        rackData: this.rackData,
        deviceList,
        CITypeRelations: this.CITypeRelations
      })

      this.unitList = unitList
      this.countList = countList
    },

    openDeviceForm(deviceData) {
      if (this.readonly) return
      this.$refs.deviceFormRef.open(deviceData)
    },

    handleDraggable({
      startUnit,
      deviceId,
      oldUnitList
    }) {
      if (this.readonly) return
      putDevice(
        this.rackData._id,
        deviceId,
        {
          to_u_start: startUnit
        }
      ).then(() => {
        this.getDeviceList()
      }).catch((error) => {
        console.log('putDevice fail', error)
        this.unitList = oldUnitList
      })
    },

    migrateDevice(deviceId) {
      if (this.readonly) return
      this.$refs.migrateModalRef.open({
        deviceId,
        rackId: this.rackData._id
      })
    },

    refreshRackAllData() {
      this.getRackList()
      this.getDeviceList()
    },

    async openDeviceDetail(data) {
      const deviceCIType = this.CITypeRelations.find((item) => item.id === data._type)
      this.deviceAttrList = deviceCIType?.attributes || []
      this.deviceCITypeId = data?._type

      this.$nextTick(() => {
        this.$refs.CIdetailRef.create(data._id)
      })
    }
  }
}
</script>

<style lang="less" scoped>
.rack-view {
  display: flex;
  overflow-y: auto;
  overflow-x: hidden;
  max-height: calc(100vh - 160px);

  &-col {
    width: 50%;
  }
}
</style>
