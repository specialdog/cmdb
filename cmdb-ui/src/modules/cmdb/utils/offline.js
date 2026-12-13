/**
 * offline 属性统一判定。
 * 后端布尔属性可能以 true / 1 / 'true' / '1' 返回，这里收敛成一个判断，
 * 避免各处用 if (row.offline) 这种隐式转换漏判（例如 'false' 字符串为真值）。
 */
export function isOfflineCI(ci) {
  const value = ci?.offline

  if (value === true) {
    return true
  }

  if (typeof value === 'string') {
    return ['true', '1', 'yes'].includes(value.trim().toLowerCase())
  }

  return value === 1
}

/**
 * 过滤掉已下线（offline=true）的 CI。
 * 用于导出、功率/U 位统计等「只关心在架设备」的场景。
 */
export function excludeOfflineCIs(list) {
  return (list || []).filter((ci) => !isOfflineCI(ci))
}
