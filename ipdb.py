"""离线 IPv4 省份查询（纯标准库，读取 ip2region_v4.xdb，无需外网）。

xdb v3 结构（详见 ip2region 官方 Python binding）：
  - 头部 256 字节：version(u16)=3, indexPolicy(u16), createdAt(u32),
    startIndexPtr(u32)=256, endIndexPtr(u32), ipVersion(u16)=4, runtimePtrBytes(u16)=8
  - 向量索引 256*256*8 字节：按 IP 前两段定位段索引的起止偏移
  - 段索引每条 14 字节：startIP(4B, 低字节在前) + endIP(4B) + dataLen(u16) + dataPtr(u32)
  - 数据区：dataPtr 处 dataLen 字节，"国家|区域|省份|城市|ISP"，0 表示未知
"""

import ipaddress
import struct
from functools import lru_cache
from pathlib import Path

XDB_PATH = Path(__file__).resolve().parent / "ip2region_v4.xdb"

HEADER_LEN = 256
VECTOR_INDEX_LEN = 256 * 256 * 8
V4_INDEX_SIZE = 14


@lru_cache(maxsize=1)
def _load_xdb():
    try:
        with open(XDB_PATH, "rb") as f:
            data = f.read()
        version = struct.unpack_from("<H", data, 0)[0]
        ip_version = struct.unpack_from("<H", data, 16)[0]
        if version < 2 or ip_version != 4 or len(data) < HEADER_LEN + VECTOR_INDEX_LEN:
            return None
        return data
    except (OSError, struct.error):
        return None


def lookup_offline(ip: str) -> str:
    """返回省份名；无法解析时返回空字符串。"""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ""
    if addr.version != 4:
        return ""

    data = _load_xdb()
    if data is None:
        return ""

    ip_bytes = addr.packed
    idx = (ip_bytes[0] * 256 + ip_bytes[1]) * 8 + HEADER_LEN
    s_ptr, e_ptr = struct.unpack_from("<II", data, idx)
    if s_ptr == 0 or e_ptr == 0:
        return ""

    target = int(addr)
    low, high = 0, int((e_ptr - s_ptr) / V4_INDEX_SIZE) - 1
    d_len, d_ptr = 0, 0
    while low <= high:
        mid = (low + high) >> 1
        pos = s_ptr + mid * V4_INDEX_SIZE
        start_ip, end_ip = struct.unpack_from("<II", data, pos)
        if target > end_ip:
            low = mid + 1
        elif target < start_ip:
            high = mid - 1
        else:
            d_len, d_ptr = struct.unpack_from("<HI", data, pos + 8)
            break

    if d_len == 0 or d_ptr + d_len > len(data):
        return ""

    region = data[d_ptr:d_ptr + d_len].decode("utf-8", errors="ignore")
    parts = region.split("|")
    if len(parts) < 2:
        return ""
    country = parts[0].strip()
    if country in ("0", "内网IP", ""):
        return ""
    if country != "中国":
        # 海外 IP 展示国家名，不把美国的州误当成省份
        return country
    province = parts[1].strip()
    if province in ("0", ""):
        return ""
    return province
