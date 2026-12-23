"""局域网地址发现，只用于生成手机端可访问的本机链接。"""

from __future__ import annotations

import ipaddress
import socket
import sys

# ctypes.wintypes 只在 Windows 存在。这里必须等真正运行在 Windows 上才导入并
# 定义对应的结构体，否则 Android / Linux 连导入 silverledger.server 都会失败。
if sys.platform == "win32":
    from ctypes import POINTER, Structure, byref, c_char_p, c_int, c_ubyte, c_void_p, cast, string_at
    from ctypes import wintypes


def _usable_lan_ipv4(value: str) -> bool:
    try:
        address = ipaddress.IPv4Address(value)
    except ValueError:
        return False
    return bool(
        address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_unspecified
        and not address.is_multicast
    )


def _default_route_ipv4() -> str:
    """UDP connect 只查询路由表，不会发送数据。"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 80))
            return probe.getsockname()[0]
    except OSError:
        return ""


def _hostname_ipv4_addresses() -> list[str]:
    try:
        records = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        return []
    return [record[4][0] for record in records]


if sys.platform == "win32":
    class _SocketAddress(Structure):
        _fields_ = [("lpSockaddr", c_void_p), ("iSockaddrLength", c_int)]

    class _UnicastAddress(Structure):
        pass

    _UnicastAddress._fields_ = [
        ("Length", wintypes.ULONG),
        ("Flags", wintypes.DWORD),
        ("Next", POINTER(_UnicastAddress)),
        ("Address", _SocketAddress),
        ("PrefixOrigin", c_int),
        ("SuffixOrigin", c_int),
        ("DadState", c_int),
        ("ValidLifetime", wintypes.ULONG),
        ("PreferredLifetime", wintypes.ULONG),
        ("LeaseLifetime", wintypes.ULONG),
        ("OnLinkPrefixLength", c_ubyte),
    ]

    class _AdapterAddresses(Structure):
        pass

    _AdapterAddresses._fields_ = [
        ("Length", wintypes.ULONG),
        ("IfIndex", wintypes.DWORD),
        ("Next", POINTER(_AdapterAddresses)),
        ("AdapterName", c_char_p),
        ("FirstUnicastAddress", POINTER(_UnicastAddress)),
        ("FirstAnycastAddress", c_void_p),
        ("FirstMulticastAddress", c_void_p),
        ("FirstDnsServerAddress", c_void_p),
        ("DnsSuffix", wintypes.LPWSTR),
        ("Description", wintypes.LPWSTR),
        ("FriendlyName", wintypes.LPWSTR),
        ("PhysicalAddress", c_ubyte * 8),
        ("PhysicalAddressLength", wintypes.DWORD),
        ("Flags", wintypes.DWORD),
        ("Mtu", wintypes.DWORD),
        ("IfType", wintypes.DWORD),
        ("OperStatus", c_int),
    ]


def _windows_adapter_addresses() -> list[tuple[str, str]]:
    """枚举已启用的 Windows 网卡（含没有默认路由的 WLAN）；失败时返回空列表。"""
    if sys.platform != "win32":
        return []
    try:
        from ctypes import windll

        get_adapters = windll.iphlpapi.GetAdaptersAddresses
        get_adapters.argtypes = [wintypes.ULONG, wintypes.ULONG, c_void_p, POINTER(_AdapterAddresses), POINTER(wintypes.ULONG)]
        get_adapters.restype = wintypes.ULONG
        flags = 0x0002 | 0x0004 | 0x0008  # 跳过任播、组播和 DNS 服务器
        size = wintypes.ULONG(16 * 1024)
        for _ in range(3):
            buffer = (c_ubyte * size.value)()
            pointer = cast(buffer, POINTER(_AdapterAddresses))
            result = get_adapters(2, flags, None, pointer, byref(size))
            if result == 0:
                break
            if result != 111:  # ERROR_BUFFER_OVERFLOW
                return []
        else:
            return []
        found: list[tuple[str, str]] = []
        adapter = pointer.contents
        while adapter:
            # IfOperStatusUp = 1；跳过未启用的网卡。
            if adapter.OperStatus == 1:
                name = adapter.FriendlyName or ""
                unicast = adapter.FirstUnicastAddress
                while unicast:
                    item = unicast.contents.Address
                    if item.lpSockaddr and item.iSockaddrLength >= 16:
                        raw = string_at(item.lpSockaddr, min(item.iSockaddrLength, 16))
                        if int.from_bytes(raw[0:2], "little") == 2:
                            found.append((socket.inet_ntop(socket.AF_INET, raw[4:8]), name))
                    unicast = unicast.contents.Next
            adapter = adapter.Next.contents if adapter.Next else None
        return found
    except (AttributeError, OSError, ValueError):
        return []


def _is_virtual_name(name: str) -> bool:
    lowered = name.casefold()
    markers = ("vmware", "vmnet", "virtualbox", "hyper-v", "vethernet", "wsl", "docker", "loopback", "vpn", "tap-windows", "tailscale", "zerotier")
    return any(marker in lowered for marker in markers)


def lan_addresses() -> list[tuple[str, str]]:
    """返回按推荐顺序去重的 (IPv4, 网卡名)；默认路由地址永远排第一。"""
    primary = _default_route_ipv4()
    collected: list[tuple[str, str]] = []
    if _usable_lan_ipv4(primary):
        collected.append((primary, ""))

    windows = _windows_adapter_addresses() if sys.platform == "win32" else []
    for address, name in windows:
        if _usable_lan_ipv4(address) and all(item[0] != address for item in collected):
            collected.append((address, name))

    for address in _hostname_ipv4_addresses():
        if _usable_lan_ipv4(address) and all(item[0] != address for item in collected):
            collected.append((address, ""))

    # 默认路由是第一选择；其余物理网卡优先于虚拟机网卡，且保持系统返回顺序。
    primary_items = collected[:1] if primary and collected and collected[0][0] == primary else []
    others = [item for item in collected if item not in primary_items]
    physical = [item for item in others if not _is_virtual_name(item[1])]
    virtual = [item for item in others if _is_virtual_name(item[1])]
    return primary_items + physical + virtual


def lan_ipv4_addresses() -> list[str]:
    return [address for address, _ in lan_addresses()]
