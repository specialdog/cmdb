/**
 * 机房 3D 模型注册表
 *
 * 一个 3D 模型文件对应若干 CMDB 机房节点（如 212-1机房 / 212-2机房 / 212-3机房 共用一份 212 模型）。
 * 入口显隐、机房列表加载、CMDB 机架名 → 模型 rack_key 的映射都以这里为准。
 */
export const DCIM_3D_MODELS = [
  {
    id: '212',
    title: '蒙民伟楼212机房',
    // 相对 public/ 的静态文件路径
    file: 'dcim3d/212.html',
    // CMDB 树上机房（dcim_server_room）的 name，必须与 dcim/tree_view 返回的 name 完全一致
    roomNames: ['212-1机房', '212-2机房', '212-3机房'],
    /**
     * CMDB 机架名 → 3D 模型里的 rack_key
     * 例："3-A01" → "M03-A01"（前缀数字是模组号，模型里补零两位）
     * 返回空串表示该条目不是机架（如 空调、柱子）
     */
    rackKey(name) {
      const m = /^(\d+)-([AB]\d+)$/.exec(String(name || '').trim())
      if (!m) return ''
      const moduleNo = String(Number(m[1]))
      const pad = moduleNo.length < 2 ? `0${moduleNo}` : moduleNo
      return `M${pad}-${m[2]}`
    }
  }
]

export function findModelByRoomName(name) {
  const target = String(name || '').trim()
  if (!target) return null
  return DCIM_3D_MODELS.find((item) => item.roomNames.includes(target)) || null
}
