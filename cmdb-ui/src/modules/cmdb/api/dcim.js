import { axios } from '@/utils/request'

export function getDCIMTreeView(params) {
  return axios({
    url: '/v0.1/dcim/tree_view ',
    method: 'GET',
    params
  })
}

export function getDCIMById(type, id) {
  return axios({
    url: `/v0.1/dcim/${type}/${id}`,
    method: 'GET'
  })
}

export function postDCIM(type, data) {
  return axios({
    url: `/v0.1/dcim/${type}`,
    method: 'POST',
    data
  })
}

export function putDCIM(type, id, data) {
  return axios({
    url: `/v0.1/dcim/${type}/${id}`,
    method: 'PUT',
    data
  })
}

export function deleteDCIM(type, id, data = {}) {
  return axios({
    url: `/v0.1/dcim/${type}/${id}`,
    method: 'DELETE',
    data
  })
}

export function getDCIMRacks(id, params) {
  return axios({
    url: `/v0.1/dcim/server_room/${id}/racks`,
    method: 'GET',
    params
  })
}

// 机房内所有机架的设备，按机架 id 分组，供机架前视图总览一次性加载
export function getRoomRackDevices(id) {
  return axios({
    url: `/v0.1/dcim/server_room/${id}/rack_devices`,
    method: 'GET'
  })
}

export function postDevice(rackId, deviceId, data) {
  return axios({
    url: `/v0.1/dcim/rack/${rackId}/device/${deviceId}`,
    method: 'POST',
    data
  })
}

export function deleteDevice(rackId, deviceId, data) {
  return axios({
    url: `/v0.1/dcim/rack/${rackId}/device/${deviceId}`,
    method: 'DELETE',
    data
  })
}

export function putDevice(rackId, deviceId, data) {
  return axios({
    url: `/v0.1/dcim/rack/${rackId}/device/${deviceId}`,
    method: 'PUT',
    data
  })
}

export function migrateDevice(rackId, deviceId, data) {
  return axios({
    url: `/v0.1/dcim/rack/${rackId}/device/${deviceId}/migrate`,
    method: 'PUT',
    data
  })
}

export function getDCIMHistoryOperate(params) {
  return axios({
    url: `/v0.1/dcim/history/operate`,
    method: 'GET',
    params
  })
}

export function calcUnitFreeCount() {
  return axios({
    url: `/v0.1/dcim/rack/calc_u_free_count`,
    method: 'POST'
  })
}

// 获取机架图片列表
export function getRackImages(rootId) {
  return axios({
    url: `/v0.1/dcim/${rootId}/rackimg`,
    method: 'GET'
  })
}

// 上传机架图片
export function uploadRackImage(rootId, data) {
  return axios({
    url: `/v0.1/dcim/${rootId}/rackimg`,
    method: 'POST',
    headers: { 'Content-Type': 'multipart/form-data' },
    data
  })
}

// 删除机架图片
export function deleteRackImage(rootId, data) {
  return axios({
    url: `/v0.1/dcim/${rootId}/rackimg`,
    method: 'DELETE',
    data
  })
}

export function loadLayout(params) {
  return axios({
    url: '/v0.1/dcim/layout',
    method: 'GET',
    params
  })
}

export function saveLayout(data) {
  return axios({
    url: '/v0.1/dcim/layout',
    method: 'POST',
    data
  })
}
