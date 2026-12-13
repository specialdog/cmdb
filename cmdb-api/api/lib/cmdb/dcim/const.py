# -*- coding:utf-8 -*-


from api.lib.utils import BaseEnum


class RackBuiltinAttributes(BaseEnum):
    U_COUNT = 'u_count'
    U_START = 'u_start'
    FREE_U_COUNT = 'free_u_count'
    U_SLOT_ABNORMAL = 'u_slot_abnormal'
    OFFLINE = 'offline'
    OFFLINE_REASON = 'offline_reason'


def is_offline(value):
    """offline 属性可能是 true / 1 / 'true' / '1' / 'yes'，统一判定"""
    if value is True:
        return True
    if isinstance(value, str):
        return value.strip().lower() in ('true', '1', 'yes')
    return value == 1


# 未分配 U 位的哨兵值：u_start 配置为必填时，用它表示“不在机架上”（0 不是合法 U 位）
U_START_UNASSIGNED = 0


def u_start_occupied(value):
    """返回有效的 U 位（int > 0），空 / 0 / 非数字一律视为不占位，返回 None"""
    if value is None or value == '':
        return None

    try:
        value = int(value)
    except (TypeError, ValueError):
        return None

    return value if value > 0 else None


class OperateTypeEnum(BaseEnum):
    ADD_DEVICE = "0"
    REMOVE_DEVICE = "1"
    MOVE_DEVICE = "2"
