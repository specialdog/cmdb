# -*- coding:utf-8 -*-

import itertools
import redis_lock
from flask import abort

from api.extensions import rd
from api.lib.cmdb.cache import CITypeCache
from api.lib.cmdb.ci import CIManager
from api.lib.cmdb.ci import CIRelationManager
from api.lib.cmdb.const import BuiltinModelEnum
from api.lib.cmdb.dcim.base import DCIMBase
from api.lib.cmdb.dcim.const import is_offline
from api.lib.cmdb.dcim.const import OperateTypeEnum
from api.lib.cmdb.dcim.const import RackBuiltinAttributes
from api.lib.cmdb.dcim.const import U_START_UNASSIGNED
from api.lib.cmdb.dcim.const import u_start_occupied
from api.lib.cmdb.dcim.history import OperateHistoryManager
from api.lib.cmdb.resp_format import ErrFormat
from api.lib.cmdb.search.ci.db.search import Search as SearchFromDB
from api.lib.cmdb.search.ci_relation.search import Search as RelationSearch
from api.models.cmdb import CI
from api.models.cmdb import CIRelation


class RackManager(DCIMBase):
    def __init__(self):
        super(RackManager, self).__init__()

        self.ci_type = CITypeCache.get(BuiltinModelEnum.DCIM_RACK) or abort(
            404, ErrFormat.dcim_builtin_model_not_found.format(BuiltinModelEnum.DCIM_RACK))

        self.type_id = self.ci_type.id

    @classmethod
    def get_rack_id_by_device(cls, device_id):
        """设备所属机架 id；设备未挂机架时返回 None"""
        rack_type = CITypeCache.get(BuiltinModelEnum.DCIM_RACK)
        if not rack_type or not device_id:
            return None

        relation = CIRelation.get_by(second_ci_id=device_id, only_query=True).join(
            CI, CI.id == CIRelation.first_ci_id).filter(CI.type_id == rack_type.id).first()

        return relation.first_ci_id if relation else None

    @classmethod
    def refresh_free_u_count(cls, rack_id):
        """按当前 U 位占用重算机架的可用 U 数（已下线设备不占 U）"""
        if not rack_id:
            return

        free_u_count = cls.calc_u_free_count(rack_id)
        CIManager().update(rack_id, _sync=True, **{RackBuiltinAttributes.FREE_U_COUNT: free_u_count})

    @classmethod
    def set_offline(cls, device_id, offline, reason=None):
        """offline 语义统一入口：下线即不占 U 位。

        - 下线：offline=True，u_start 置哨兵值 0（未分配 U 位），并重算所属机架可用 U
        - 上线：offline=False，U 位由机架视图重新分配
        """
        payload = {RackBuiltinAttributes.OFFLINE: bool(offline)}
        if offline:
            # 显式置 0：移除设备时关系已先删，此时离线守卫查不到父机架
            payload[RackBuiltinAttributes.U_START] = U_START_UNASSIGNED
            if reason is not None:
                payload[RackBuiltinAttributes.OFFLINE_REASON] = reason

        CIManager().update(device_id, _sync=True, **payload)

    @classmethod
    def repair_offline_devices(cls):
        """一次性修复历史脏数据：offline=true 但仍占着 u_start 的设备。

        逐台把 u_start 置为哨兵值 0（未分配 U 位）并重算所属机架可用 U，
        返回 (修复设备数, 涉及机架数)
        """
        rack_type = CITypeCache.get(BuiltinModelEnum.DCIM_RACK)
        if not rack_type:
            return 0, 0

        racks, _, _, _, _, _ = SearchFromDB(
            "_type:{}".format(rack_type.id),
            count=10000000,
            fl=[RackBuiltinAttributes.U_COUNT],
            parent_node_perm_passed=True).search()

        fixed_device, fixed_rack = 0, 0
        for rack in racks:
            devices, _, _, _, _, _ = RelationSearch(
                [rack['_id']],
                level=[1],
                fl=[RackBuiltinAttributes.U_START, RackBuiltinAttributes.OFFLINE],
                count=1000000).search()

            dirty = [device for device in devices
                     if is_offline(device.get(RackBuiltinAttributes.OFFLINE))
                     and u_start_occupied(device.get(RackBuiltinAttributes.U_START))]

            if not dirty:
                continue

            for device in dirty:
                CIManager().update(device['_id'], _sync=True,
                                   **{RackBuiltinAttributes.U_START: U_START_UNASSIGNED})
                fixed_device += 1

            cls.refresh_free_u_count(rack['_id'])
            fixed_rack += 1

        return fixed_device, fixed_rack

    @classmethod
    def update(cls, _id, **kwargs):
        if RackBuiltinAttributes.U_COUNT in kwargs:
            devices, _, _, _, _, _ = RelationSearch(
                [_id],
                level=[1],
                fl=[RackBuiltinAttributes.U_COUNT, RackBuiltinAttributes.U_START, RackBuiltinAttributes.OFFLINE],
                count=1000000).search()
            for device in devices:
                # 已下线设备不占 U 位，不参与机架总 U 数的合法性校验
                if is_offline(device.get(RackBuiltinAttributes.OFFLINE)):
                    continue
                u_start = u_start_occupied(device.get(RackBuiltinAttributes.U_START))
                u_count = device.get(RackBuiltinAttributes.U_COUNT) or 2
                if u_start and u_start + u_count - 1 > kwargs[RackBuiltinAttributes.U_COUNT]:
                    return abort(400, ErrFormat.dcim_rack_u_count_invalid)

        CIManager().update(_id, _sync=True, **kwargs)

        if RackBuiltinAttributes.U_COUNT in kwargs:
            payload = {RackBuiltinAttributes.FREE_U_COUNT: cls.calc_u_free_count(_id)}

            CIManager().update(_id, _sync=True, **payload)

    def delete(self, _id):
        super(RackManager, self).delete(_id)

        payload = {RackBuiltinAttributes.U_START: U_START_UNASSIGNED}
        _, _, second_cis = CIRelationManager.get_second_cis(_id, per_page='all')
        for ci in second_cis:
            CIManager().update(ci['_id'], **payload)

    @staticmethod
    def calc_u_free_count(rack_id, device_id=None, u_start=None, u_count=None):
        rack = CIManager.get_ci_by_id(rack_id, need_children=False)
        if not rack.get(RackBuiltinAttributes.U_COUNT):
            return 0

        if device_id is not None and u_count is None:
            ci = CIManager().get_ci_by_id(device_id, need_children=False)
            u_count = ci.get(RackBuiltinAttributes.U_COUNT) or 2

        if u_start and u_start + u_count - 1 > rack.get(RackBuiltinAttributes.U_COUNT):
            return abort(400, ErrFormat.dcim_rack_u_slot_invalid)

        devices, _, _, _, _, _ = RelationSearch(
            [rack_id],
            level=[1],
            fl=[RackBuiltinAttributes.U_COUNT, RackBuiltinAttributes.U_START, RackBuiltinAttributes.OFFLINE],
            count=1000000).search()

        u_count_sum = 0
        for device in devices:
            # 已下线或未分配 U 位的设备都不算占用
            if is_offline(device.get(RackBuiltinAttributes.OFFLINE)):
                continue

            _u_start = u_start_occupied(device.get(RackBuiltinAttributes.U_START))
            _u_count = device.get(RackBuiltinAttributes.U_COUNT) or 2
            if not _u_start:
                continue

            u_count_sum += _u_count

            if device_id is not None and device.get('_id') != device_id and set(range(u_start, u_start + u_count)) & set(
                    range(_u_start, _u_start + _u_count)):
                return abort(400, ErrFormat.dcim_rack_u_slot_invalid)

        return rack[RackBuiltinAttributes.U_COUNT] - u_count_sum

    def check_u_slot(self):
        racks, _, _, _, _, _ = SearchFromDB(
            "_type:{}".format(self.type_id),
            count=10000000,
            fl=[RackBuiltinAttributes.U_START, RackBuiltinAttributes.U_COUNT, RackBuiltinAttributes.U_SLOT_ABNORMAL],
            parent_node_perm_passed=True).search()

        for rack in racks:
            devices, _, _, _, _, _ = RelationSearch(
                [rack['_id']],
                level=[1],
                fl=[RackBuiltinAttributes.U_COUNT, RackBuiltinAttributes.U_START, RackBuiltinAttributes.OFFLINE],
                count=1000000).search()

            u_slot_sets = []
            for device in devices:
                # 已下线设备不占 U 位，不参与 U 位重叠判断
                if is_offline(device.get(RackBuiltinAttributes.OFFLINE)):
                    continue
                u_start = u_start_occupied(device.get(RackBuiltinAttributes.U_START))
                u_count = device.get(RackBuiltinAttributes.U_COUNT) or 2
                if u_start:
                    u_slot_sets.append(set(range(u_start, u_start + u_count)))

            if len(u_slot_sets) > 1:
                u_slot_abnormal = False
                for a, b in itertools.combinations(u_slot_sets, 2):
                    if a.intersection(b):
                        u_slot_abnormal = True
                        break
                if u_slot_abnormal != rack.get(RackBuiltinAttributes.U_SLOT_ABNORMAL):
                    payload = {RackBuiltinAttributes.U_SLOT_ABNORMAL: u_slot_abnormal}
                    CIManager().update(rack['_id'], **payload)

    def add_device(self, rack_id, device_id, u_start, u_count=None):
        with (redis_lock.Lock(rd.r, "DCIM_RACK_OPERATE_{}".format(rack_id), expire=10)):
            self.calc_u_free_count(rack_id, device_id, u_start, u_count)

            self.add_relation(rack_id, device_id)

            payload = {
                RackBuiltinAttributes.U_START: u_start,
                RackBuiltinAttributes.OFFLINE: False,
                RackBuiltinAttributes.OFFLINE_REASON: None,  # 重新上架时清掉旧的下线原因
            }
            if u_count:
                payload[RackBuiltinAttributes.U_COUNT] = u_count
            CIManager().update(device_id, _sync=True, **payload)

            payload = {
                RackBuiltinAttributes.FREE_U_COUNT: self.calc_u_free_count(rack_id, device_id, u_start, u_count)}
            CIManager().update(rack_id, _sync=True, **payload)

        OperateHistoryManager().add(operate_type=OperateTypeEnum.ADD_DEVICE, rack_id=rack_id, ci_id=device_id)

    def remove_device(self, rack_id, device_id, reason):
        with (redis_lock.Lock(rd.r, "DCIM_RACK_OPERATE_{}".format(rack_id), expire=10)):
            CIRelationManager.delete_3(rack_id, device_id, apply_async=False, valid=False)

            # 关系已删除，set_offline 内部的机架重算查不到父机架，这里显式重算
            self.set_offline(device_id, True, reason)
            self.refresh_free_u_count(rack_id)

        OperateHistoryManager().add(operate_type=OperateTypeEnum.REMOVE_DEVICE, rack_id=rack_id, ci_id=device_id, reason=reason)

    def move_device(self, rack_id, device_id, to_u_start):
        with (redis_lock.Lock(rd.r, "DCIM_RACK_OPERATE_{}".format(rack_id), expire=10)):
            payload = {RackBuiltinAttributes.FREE_U_COUNT: self.calc_u_free_count(rack_id, device_id, to_u_start)}
            CIManager().update(rack_id, _sync=True, **payload)

            CIManager().update(device_id, _sync=True, **{RackBuiltinAttributes.U_START: to_u_start})

        OperateHistoryManager().add(operate_type=OperateTypeEnum.MOVE_DEVICE, rack_id=rack_id, ci_id=device_id)

    def migrate_device(self, rack_id, device_id, to_rack_id, to_u_start):
        with (redis_lock.Lock(rd.r, "DCIM_RACK_OPERATE_{}".format(rack_id), expire=10)):
            self.calc_u_free_count(to_rack_id, device_id, to_u_start)

            if rack_id != to_rack_id:
                CIRelationManager.delete_3(rack_id, device_id, apply_async=False, valid=False)

                self.add_relation(to_rack_id, device_id)

                payload = {
                    RackBuiltinAttributes.FREE_U_COUNT: self.calc_u_free_count(to_rack_id, device_id, to_u_start)}
                CIManager().update(to_rack_id, _sync=True, **payload)

            CIManager().update(device_id, _sync=True, **{RackBuiltinAttributes.U_START: to_u_start})

            if rack_id != to_rack_id:
                payload = {RackBuiltinAttributes.FREE_U_COUNT: self.calc_u_free_count(rack_id)}
                CIManager().update(rack_id, _sync=True, **payload)

        OperateHistoryManager().add(operate_type=OperateTypeEnum.REMOVE_DEVICE, rack_id=rack_id, ci_id=device_id)
        OperateHistoryManager().add(operate_type=OperateTypeEnum.ADD_DEVICE, rack_id=to_rack_id, ci_id=device_id)
