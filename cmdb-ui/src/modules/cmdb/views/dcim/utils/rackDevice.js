import _ from 'lodash'
import { v4 as uuidv4 } from 'uuid'
import {
  DEVICE_CITYPE_MANUFACTURER2,
  STORAGE_CITYPE_MANUFACTURER,
  DEVICE_CITYPE_NAME
} from '../constants.js'
import { isOfflineCI } from '../../../utils/offline'

/**
 * 解析设备前/后视图图片
 * 机架详情与机架前视图总览共用，保证两处图片规则一致
 */
export function getDeviceViewImage(name, manu, u_count, serverName) {
  const image = {
    front: require('@/modules/cmdb/assets/dcim/device/server_front.png'),
    rear: require('@/modules/cmdb/assets/dcim/device/server_rear.png')
  }

  const serverContext = require.context('@/modules/cmdb/assets/dcim/device/server',
    false,
    /\.png$/
  )
  const storageContext = require.context('@/modules/cmdb/assets/dcim/device/storage',
    false,
    /\.png$/
  )

  // 从指定 context 解析前/后视图：前视图缺失回退 front_1u，后视图缺失回退 rear_1u，
  // 若目录内连 front_1u/rear_1u 也没有，则回退到通用 server_front/rear 图
  const resolveByContext = (context, frontFileName) => {
    const keys = context.keys()
    const rearFileName = `rear_${u_count}u.png`
    image.front = keys.includes(`./${frontFileName}`)
      ? context(`./${frontFileName}`)
      : (keys.includes('./front_1u.png') ? context('./front_1u.png') : image.front)
    image.rear = keys.includes(`./${rearFileName}`)
      ? context(`./${rearFileName}`)
      : (keys.includes('./rear_1u.png') ? context('./rear_1u.png') : image.rear)
  }

  switch (name) {
    case DEVICE_CITYPE_NAME.ROUTER:
      image.front = require('@/modules/cmdb/assets/dcim/device/router_front.png')
      image.rear = require('@/modules/cmdb/assets/dcim/device/router_rear.png')
      break
    case DEVICE_CITYPE_NAME.FIRE_WALL:
      image.front = require('@/modules/cmdb/assets/dcim/device/firewall_front.png')
      image.rear = require('@/modules/cmdb/assets/dcim/device/firewall_rear.png')
      break
    case DEVICE_CITYPE_NAME.STORAGE: {
      const serverNameStr = String(serverName || '')
      const STORAGE_KEYWORDS = ['盘柜', '盘框', '存储', '3par', '3PAR', 'storeone', 'Storeone']
      const isStorageCabinet = STORAGE_KEYWORDS.some(keyword => serverNameStr.includes(keyword)) && !serverNameStr.includes('控制器')

      let frontFileName = `front_${u_count}u.png`
      if (manu in STORAGE_CITYPE_MANUFACTURER) {
        if (isStorageCabinet) {
          frontFileName = `${STORAGE_CITYPE_MANUFACTURER[manu]}_${u_count}u.png`
        } else {
          frontFileName = `front_${u_count}u.png`
        }
      }
      resolveByContext(storageContext, frontFileName)
      break
    }
    case DEVICE_CITYPE_NAME.SERVER: {
      let frontFileName
      if (manu in DEVICE_CITYPE_MANUFACTURER2) {
        frontFileName = `${DEVICE_CITYPE_MANUFACTURER2[manu]}_${u_count}u.png`
      } else {
        frontFileName = `front_${u_count}u.png`
      }
      resolveByContext(serverContext, frontFileName)
      break
    }
    case DEVICE_CITYPE_NAME.RAID:
      image.front = require('@/modules/cmdb/assets/dcim/device/raid_front.png')
      image.rear = require('@/modules/cmdb/assets/dcim/device/raid_rear.png')
      break
    case DEVICE_CITYPE_NAME.SWITCH:
    case DEVICE_CITYPE_NAME.FC_SWITCH:
    case DEVICE_CITYPE_NAME.F5:
      image.front = require('@/modules/cmdb/assets/dcim/device/switch_front.png')
      image.rear = require('@/modules/cmdb/assets/dcim/device/switch_rear.png')
      break
    default:
      break
  }

  return image
}

/**
 * 解析功率相关字段。
 * 这两个属性可能是数字、数字字符串，也可能不存在或为空，统一按「正数才算有效」处理
 */
export function parsePositiveNumber(value) {
  if (value === null || value === undefined || value === '') {
    return 0
  }

  const num = Number(String(value).trim())
  return Number.isFinite(num) && num > 0 ? num : 0
}

/**
 * 单台设备的功率显示：1000W*2 / 1000W / ''
 * 缺少 power_wattage 时整条不显示；缺少 power_count 时只显示单电源功率
 */
export function getDevicePowerText(device) {
  const wattage = parsePositiveNumber(device?.power_wattage)
  if (!wattage) {
    return ''
  }

  const wattageText = `${Math.round(wattage)}W`
  const count = parsePositiveNumber(device?.power_count)

  return count > 1 ? `${wattageText}*${Math.round(count)}` : wattageText
}

/**
 * 单台设备的功率合计（瓦）：power_wattage * power_count，任一缺失按 0 计
 */
export function getDeviceTotalPower(device) {
  const wattage = parsePositiveNumber(device?.power_wattage)
  if (!wattage) {
    return 0
  }

  const count = parsePositiveNumber(device?.power_count)
  return wattage * (count || 1)
}

/**
 * 给设备补充展示字段（图片、名称、图标、模型别名）
 */
export function decorateDeviceList(deviceList, CITypeRelations = []) {
  const CITypeMap = CITypeRelations.reduce((map, cur) => {
    map[cur.id] = cur
    return map
  }, {})

  const _deviceList = _.cloneDeep(deviceList || [])

  _deviceList.forEach((device) => {
    const CITYpe = CITypeMap?.[device?._type] || {}

    const isStorageDevice = String(device?.class || '').includes('存储')
    device.deviceImage = getDeviceViewImage(
      isStorageDevice ? DEVICE_CITYPE_NAME.STORAGE : CITYpe?.name,
      device?.server_manufacturers,
      device?.u_count,
      device?.server_name
    )
    device.name = device?.[CITYpe?.show_key] || device._id || ''
    device.icon = CITYpe?.icon || ''
    device.CITypeName = CITYpe?.alias || CITYpe?.name || ''
    device.id = device._id
    device.CITypeNameEn = CITYpe?.name || ''
  })

  return _deviceList
}

/**
 * 按 U 位把设备堆叠成机架单元列表
 *
 * 已下线（offline=true）设备不占 U 位：单独放进 offlineList 返回，
 * 不参与 U 位堆叠、异常合并与功率统计，避免它把同 U 位的正常设备吞进异常块。
 *
 * @returns {{ unitList: Array, countList: Array, offlineList: Array }}
 */
export function buildRackUnitList({ rackData = {}, deviceList = [], CITypeRelations = [] }) {
  const allDeviceList = decorateDeviceList(deviceList, CITypeRelations)

  const offlineList = allDeviceList.filter((device) => isOfflineCI(device))
  // u_start 缺失 / 为 0 的设备视为未分配 U 位，同样不参与占位（0 会把 U1、U2 的设备误并成异常）
  const _deviceList = allDeviceList
    .filter((device) => !isOfflineCI(device) && Number(device.u_start) > 0)
    .sort((a, b) => Number(a.u_start) - Number(b.u_start))

  // 建立设备 map, 并处理 U 位异常情况
  const deviceMap = {}
  _deviceList.forEach((device, index) => {
    if (index > 0) {
      const abnormalDevice = _deviceList.slice(0, index).find((item) => {
        const unitCount = item.abnormal ? item.abnormalUnitcount : item.u_count

        return item.u_start <= device.u_start && device.u_start <= (item.u_start + unitCount - 1)
      })

      if (abnormalDevice) {
        abnormalDevice.abnormal = true
        const endCount = Math.max(abnormalDevice.u_start + abnormalDevice.u_count, device.u_start + device.u_count)
        abnormalDevice.abnormalUnitcount = endCount - abnormalDevice.u_start

        if (abnormalDevice?.abnormalList?.length) {
          abnormalDevice.abnormalList.push(device)
        } else {
          abnormalDevice.abnormalList = [device]
        }
      } else {
        deviceMap[device.u_start] = device
      }
    } else {
      deviceMap[device.u_start] = device
    }
  })

  let unitIndex = 1
  const unitList = []
  const uCount = Number(rackData.u_count) || 0

  while (unitIndex <= uCount) {
    if (deviceMap[unitIndex]) {
      const device = deviceMap[unitIndex]
      // u_count 缺失时按 1U 处理，避免 unitIndex 变成 NaN 导致死循环
      const rawUnitCount = device?.abnormal ? device.abnormalUnitcount : device.u_count
      const unitCount = Math.max(Number(rawUnitCount) || 1, 1)

      unitList.push({
        ...device,
        unitCount,
        type: 'device',
        key: uuidv4(),
        abnormal: device?.abnormal ?? false,
        abnormalList: device.abnormalList
      })

      unitIndex += unitCount
      device.assign = true
    } else {
      unitList.push({
        type: 'gap',
        unitCount: 1,
        key: uuidv4()
      })
      unitIndex += 1
    }
  }

  return {
    unitList: _.reverse(unitList),
    countList: Array.from({ length: uCount }, (_, i) => uCount - i),
    offlineList
  }
}
