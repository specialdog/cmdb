# -*- coding:utf-8 -*-


import itertools

from flask import abort

from api.lib.cmdb.cache import CITypeCache
from api.lib.cmdb.ci import CITypeRelationManager
from api.lib.cmdb.const import BuiltinModelEnum
from api.lib.cmdb.dcim.base import DCIMBase
from api.lib.cmdb.dcim.const import RackBuiltinAttributes
from api.lib.cmdb.resp_format import ErrFormat
from api.lib.cmdb.search.ci.db.search import Search as SearchFromDB
from api.models.cmdb import CI
from api.models.cmdb import CIRelation


class ServerRoomManager(DCIMBase):
    def __init__(self):
        super(ServerRoomManager, self).__init__()

        self.ci_type = CITypeCache.get(BuiltinModelEnum.DCIM_SERVER_ROOM) or abort(
            404, ErrFormat.dcim_builtin_model_not_found.format(BuiltinModelEnum.DCIM_SERVER_ROOM))
        self.type_id = self.ci_type.id

    @staticmethod
    def get_racks(_id, q=None):
        rack_type = CITypeCache.get(BuiltinModelEnum.DCIM_RACK) or abort(
            404, ErrFormat.dcim_builtin_model_not_found.format(BuiltinModelEnum.DCIM_RACK))

        relations = CIRelation.get_by(first_ci_id=_id, only_query=True).join(
            CI, CI.id == CIRelation.second_ci_id).filter(CI.type_id == rack_type.id)
        rack_ids = [i.second_ci_id for i in relations]

        q = "_type:{}".format(rack_type.id) if not q else "_type:{},{}".format(rack_type.id, q)
        if rack_ids:
            response, _, _, _, numfound, _ = SearchFromDB(
                q,
                ci_ids=list(rack_ids),
                count=1000000,
                parent_node_perm_passed=True).search()
        else:
            response, numfound = [], 0

        counter = dict(rack_count=numfound)
        u_count = 0
        free_u_count = 0
        for i in response:
            _u_count = i.get(RackBuiltinAttributes.U_COUNT) or 0
            u_count += _u_count
            free_u_count += (_u_count if i.get(RackBuiltinAttributes.FREE_U_COUNT) is None else
                             i.get(RackBuiltinAttributes.FREE_U_COUNT))
        counter["u_count"] = u_count
        counter["u_used_count"] = u_count - free_u_count
        counter["device_count"] = CIRelation.get_by(only_query=True).filter(
            CIRelation.first_ci_id.in_(rack_ids)).count()

        return counter, response

    @staticmethod
    def get_rack_ids(room_id):
        rack_type = CITypeCache.get(BuiltinModelEnum.DCIM_RACK) or abort(
            404, ErrFormat.dcim_builtin_model_not_found.format(BuiltinModelEnum.DCIM_RACK))

        relations = CIRelation.get_by(first_ci_id=room_id, only_query=True).join(
            CI, CI.id == CIRelation.second_ci_id).filter(CI.type_id == rack_type.id)

        return [i.second_ci_id for i in relations]

    @classmethod
    def get_rack_devices(cls, room_id):
        """
        一次返回机房内所有机架的设备（按机架分组），供机架前视图总览使用。
        避免前端按机架逐个查询关系，机架数量多时请求数线性增长。
        """
        rack_type = CITypeCache.get(BuiltinModelEnum.DCIM_RACK) or abort(
            404, ErrFormat.dcim_builtin_model_not_found.format(BuiltinModelEnum.DCIM_RACK))

        rack_ids = cls.get_rack_ids(room_id)
        if not rack_ids:
            return {}

        # 过滤掉已删除 / 不存在的子类型，避免 _type:(...) 解析时报「类型不存在」
        device_type_ids = [i for i in set(CITypeRelationManager.get_child_type_ids(rack_type.id, 1))
                           if CITypeCache.get(i)]
        if not device_type_ids:
            return {}

        relations = CIRelation.get_by(only_query=True).filter(
            CIRelation.first_ci_id.in_(rack_ids)).join(
            CI, CI.id == CIRelation.second_ci_id).filter(
            CI.type_id.in_(device_type_ids))

        rack_2_device_ids = {}
        for relation in relations:
            rack_2_device_ids.setdefault(relation.first_ci_id, []).append(relation.second_ci_id)

        device_ids = list(set(itertools.chain(*rack_2_device_ids.values())))
        if not device_ids:
            return {}

        response, _, _, _, _, _ = SearchFromDB(
            "_type:({})".format(";".join(map(str, device_type_ids))),
            count=len(device_ids),
            ci_ids=device_ids,
            parent_node_perm_passed=True).search()

        # 不做字段裁剪：设备属性量级很小，前端只取渲染所需字段即可
        device_map = {str(i.get("_id")): i for i in response if i and i.get("_id")}

        return {
            str(rack_id): [device_map[str(i)] for i in ids if str(i) in device_map]
            for rack_id, ids in rack_2_device_ids.items()
        }
