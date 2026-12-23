"""桌面端直连所需的纯标准库密码学原语。

这里只实现官方桌面客户端实际用到的几种算法：AES-CBC（本机登录缓存）、
AES-GCM（短期授权请求）和 P-256 ECDH（协商一次性会话密钥）。
不依赖第三方密码学包，也不读取或改写游戏文件。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets
from functools import lru_cache


class CryptoError(ValueError):
    """本地密文格式或密码学校验失败。消息不包含密钥或明文。"""


# ---------------------------------------------------------------------------
# AES（FIPS-197）：128 / 192 / 256 位密钥，加密与解密
# ---------------------------------------------------------------------------


def _gf_mul(a: int, b: int) -> int:
    result = 0
    for _ in range(8):
        if b & 1:
            result ^= a
        high = a & 0x80
        a = (a << 1) & 0xFF
        if high:
            a ^= 0x1B
        b >>= 1
    return result


def _gf_pow(a: int, exponent: int) -> int:
    result = 1
    while exponent:
        if exponent & 1:
            result = _gf_mul(result, a)
        a = _gf_mul(a, a)
        exponent >>= 1
    return result


def _rotl8(value: int, count: int) -> int:
    return ((value << count) | (value >> (8 - count))) & 0xFF


def _aes_sbox() -> bytes:
    boxes = bytearray(256)
    for value in range(256):
        inverse = 0 if value == 0 else _gf_pow(value, 254)
        boxes[value] = (
            inverse
            ^ _rotl8(inverse, 1)
            ^ _rotl8(inverse, 2)
            ^ _rotl8(inverse, 3)
            ^ _rotl8(inverse, 4)
            ^ 0x63
        )
    return bytes(boxes)


_SBOX = _aes_sbox()
_INV_SBOX = bytes(_SBOX.index(value) for value in range(256))
_MUL = {value: bytes(_gf_mul(value, byte) for byte in range(256)) for value in (2, 3, 9, 11, 13, 14)}

_RCON = [0]
_rcon_value = 1
for _ in range(13):
    _RCON.append(_rcon_value)
    _rcon_value = _gf_mul(_rcon_value, 2)

_SHIFT_PERM = (0, 5, 10, 15, 4, 9, 14, 3, 8, 13, 2, 7, 12, 1, 6, 11)
_INV_SHIFT_PERM = (0, 13, 10, 7, 4, 1, 14, 11, 8, 5, 2, 15, 12, 9, 6, 3)


@lru_cache(maxsize=32)
def _expand_key(key: bytes) -> tuple[bytes, ...]:
    if len(key) not in (16, 24, 32):
        raise CryptoError("AES 密钥长度无效")
    words = [list(key[offset : offset + 4]) for offset in range(0, len(key), 4)]
    nk = len(words)
    rounds = nk + 6
    for index in range(nk, 4 * (rounds + 1)):
        temp = list(words[index - 1])
        if index % nk == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[value] for value in temp]
            temp[0] ^= _RCON[index // nk]
        elif nk > 6 and index % nk == 4:
            temp = [_SBOX[value] for value in temp]
        words.append([words[index - nk][i] ^ temp[i] for i in range(4)])
    return tuple(
        bytes(byte for word in words[round_index * 4 : (round_index + 1) * 4] for byte in word)
        for round_index in range(rounds + 1)
    )


def _add_round_key(state: list[int], round_key: bytes) -> list[int]:
    return [value ^ round_key[index] for index, value in enumerate(state)]


def _shift_rows(state: list[int], inverse: bool = False) -> list[int]:
    order = _INV_SHIFT_PERM if inverse else _SHIFT_PERM
    return [state[index] for index in order]


def _mix_columns(state: list[int]) -> list[int]:
    output = [0] * 16
    for column in range(4):
        base = column * 4
        a0, a1, a2, a3 = state[base : base + 4]
        total = a0 ^ a1 ^ a2 ^ a3
        output[base] = a0 ^ total ^ _MUL[2][a0 ^ a1]
        output[base + 1] = a1 ^ total ^ _MUL[2][a1 ^ a2]
        output[base + 2] = a2 ^ total ^ _MUL[2][a2 ^ a3]
        output[base + 3] = a3 ^ total ^ _MUL[2][a3 ^ a0]
    return output


def _inv_mix_columns(state: list[int]) -> list[int]:
    output = [0] * 16
    for column in range(4):
        base = column * 4
        a0, a1, a2, a3 = state[base : base + 4]
        output[base] = _MUL[14][a0] ^ _MUL[11][a1] ^ _MUL[13][a2] ^ _MUL[9][a3]
        output[base + 1] = _MUL[9][a0] ^ _MUL[14][a1] ^ _MUL[11][a2] ^ _MUL[13][a3]
        output[base + 2] = _MUL[13][a0] ^ _MUL[9][a1] ^ _MUL[14][a2] ^ _MUL[11][a3]
        output[base + 3] = _MUL[11][a0] ^ _MUL[13][a1] ^ _MUL[9][a2] ^ _MUL[14][a3]
    return output


def _encrypt_state(state: list[int], round_keys: tuple[bytes, ...]) -> list[int]:
    rounds = len(round_keys) - 1
    state = _add_round_key(state, round_keys[0])
    for round_index in range(1, rounds):
        state = [_SBOX[value] for value in state]
        state = _shift_rows(state)
        state = _mix_columns(state)
        state = _add_round_key(state, round_keys[round_index])
    state = [_SBOX[value] for value in state]
    state = _shift_rows(state)
    return _add_round_key(state, round_keys[rounds])


def _decrypt_state(state: list[int], round_keys: tuple[bytes, ...]) -> list[int]:
    rounds = len(round_keys) - 1
    state = _add_round_key(state, round_keys[rounds])
    for round_index in range(rounds - 1, 0, -1):
        state = _shift_rows(state, inverse=True)
        state = [_INV_SBOX[value] for value in state]
        state = _add_round_key(state, round_keys[round_index])
        state = _inv_mix_columns(state)
    state = _shift_rows(state, inverse=True)
    state = [_INV_SBOX[value] for value in state]
    return _add_round_key(state, round_keys[0])


def aes_encrypt_block(key: bytes, block: bytes) -> bytes:
    """加密一个 16 字节 AES 分组。"""
    if len(block) != 16:
        raise CryptoError("AES 分组长度必须为 16 字节")
    return bytes(_encrypt_state(list(block), _expand_key(key)))


def aes_decrypt_block(key: bytes, block: bytes) -> bytes:
    """解密一个 16 字节 AES 分组。"""
    if len(block) != 16:
        raise CryptoError("AES 分组长度必须为 16 字节")
    return bytes(_decrypt_state(list(block), _expand_key(key)))


def aes_cbc_encrypt(key: bytes, iv: bytes, plaintext: bytes, *, pad: bool = True) -> bytes:
    """AES-CBC 加密，默认按 PKCS#7 补齐。"""
    if len(iv) != 16:
        raise CryptoError("AES-CBC IV 长度必须为 16 字节")
    payload = bytes(plaintext)
    if pad:
        padding = 16 - len(payload) % 16
        payload += bytes([padding]) * padding
    if not payload or len(payload) % 16:
        raise CryptoError("AES-CBC 密文长度必须为 16 字节的倍数")
    previous = iv
    output = bytearray()
    for offset in range(0, len(payload), 16):
        mixed = bytes(left ^ right for left, right in zip(payload[offset : offset + 16], previous))
        previous = aes_encrypt_block(key, mixed)
        output.extend(previous)
    return bytes(output)


def aes_cbc_decrypt(key: bytes, iv: bytes, ciphertext: bytes, *, unpad: bool = True) -> bytes:
    """AES-CBC 解密，默认校验并移除 PKCS#7 填充。"""
    if len(iv) != 16:
        raise CryptoError("AES-CBC IV 长度必须为 16 字节")
    if not ciphertext or len(ciphertext) % 16:
        raise CryptoError("AES-CBC 密文长度必须为 16 字节的倍数")
    previous = iv
    output = bytearray()
    for offset in range(0, len(ciphertext), 16):
        block = ciphertext[offset : offset + 16]
        plain = aes_decrypt_block(key, block)
        output.extend(left ^ right for left, right in zip(plain, previous))
        previous = block
    if not unpad:
        return bytes(output)
    padding = output[-1] if output else 0
    if padding < 1 or padding > 16 or output[-padding:] != bytes([padding]) * padding:
        raise CryptoError("AES-CBC 填充无效")
    return bytes(output[:-padding])


# ---------------------------------------------------------------------------
# AES-GCM（NIST SP 800-38D）：12 字节 nonce，16 字节认证标签
# ---------------------------------------------------------------------------

_GCM_REDUCTION = 0xE1000000000000000000000000000000


def _gf128_mul(x: int, y: int) -> int:
    result = 0
    value = y
    for bit in range(127, -1, -1):
        if (x >> bit) & 1:
            result ^= value
        if value & 1:
            value = (value >> 1) ^ _GCM_REDUCTION
        else:
            value >>= 1
    return result


def _ghash(hash_key: int, data: bytes) -> int:
    result = 0
    for offset in range(0, len(data), 16):
        block = int.from_bytes(data[offset : offset + 16], "big")
        result = _gf128_mul(result ^ block, hash_key)
    return result


def _inc32(counter: bytes) -> bytes:
    low = (int.from_bytes(counter[12:], "big") + 1) & 0xFFFFFFFF
    return counter[:12] + low.to_bytes(4, "big")


def _gctr(key: bytes, initial_counter: bytes, data: bytes) -> bytes:
    output = bytearray()
    counter = initial_counter
    for offset in range(0, len(data), 16):
        block = data[offset : offset + 16]
        stream = aes_encrypt_block(key, counter)
        output.extend(left ^ right for left, right in zip(block, stream[: len(block)]))
        counter = _inc32(counter)
    return bytes(output)


def _validate_gcm_inputs(key: bytes, nonce: bytes) -> None:
    if len(key) not in (16, 24, 32):
        raise CryptoError("AES-GCM 密钥长度无效")
    if len(nonce) != 12:
        raise CryptoError("AES-GCM nonce 长度必须为 12 字节")


def _gcm_authentication(hash_key: int, aad: bytes, ciphertext: bytes) -> int:
    aad_padded = aad + b"\x00" * ((-len(aad)) % 16)
    cipher_padded = ciphertext + b"\x00" * ((-len(ciphertext)) % 16)
    lengths = (len(aad) * 8).to_bytes(8, "big") + (len(ciphertext) * 8).to_bytes(8, "big")
    return _ghash(hash_key, aad_padded + cipher_padded + lengths)


def aes_gcm_encrypt(key: bytes, nonce: bytes, plaintext: bytes, aad: bytes = b"") -> bytes:
    """返回 ``ciphertext || tag``（tag 固定 16 字节）。"""
    _validate_gcm_inputs(key, nonce)
    hash_key = int.from_bytes(aes_encrypt_block(key, b"\x00" * 16), "big")
    initial_counter = nonce + b"\x00\x00\x00\x01"
    ciphertext = _gctr(key, _inc32(initial_counter), plaintext)
    tag = int.from_bytes(aes_encrypt_block(key, initial_counter), "big") ^ _gcm_authentication(
        hash_key, aad, ciphertext
    )
    return ciphertext + tag.to_bytes(16, "big")


def aes_gcm_decrypt(key: bytes, nonce: bytes, data: bytes, aad: bytes = b"") -> bytes:
    """接受 ``ciphertext || tag``，标签不匹配时抛出 :class:`CryptoError`。"""
    _validate_gcm_inputs(key, nonce)
    if len(data) < 16:
        raise CryptoError("AES-GCM 密文长度不足")
    ciphertext, tag = data[:-16], data[-16:]
    hash_key = int.from_bytes(aes_encrypt_block(key, b"\x00" * 16), "big")
    initial_counter = nonce + b"\x00\x00\x00\x01"
    expected = (
        int.from_bytes(aes_encrypt_block(key, initial_counter), "big")
        ^ _gcm_authentication(hash_key, aad, ciphertext)
    ).to_bytes(16, "big")
    if not hmac.compare_digest(expected, tag):
        raise CryptoError("AES-GCM 认证失败")
    return _gctr(key, _inc32(initial_counter), ciphertext)


# ---------------------------------------------------------------------------
# NIST P-256（secp256r1）ECDH
# ---------------------------------------------------------------------------

_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_A = (_P - 3) % _P
_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_G = (
    0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
    0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5,
)
_P256_SPKI_PREFIX = bytes.fromhex(
    "3059301306072a8648ce3d020106082a8648ce3d030107034200"
)


def _is_on_curve(point: tuple[int, int] | None) -> bool:
    if point is None:
        return False
    x, y = point
    if not (0 <= x < _P and 0 <= y < _P):
        return False
    return (y * y - (x * x * x + _A * x + _B)) % _P == 0


def _jacobian_double(point: tuple[int, int, int]) -> tuple[int, int, int]:
    x, y, z = point
    if z == 0 or y == 0:
        return (0, 1, 0)
    yy = y * y % _P
    zz = z * z % _P
    double_y = 4 * x * yy % _P
    slope = (3 * x * x + _A * zz * zz) % _P
    new_x = (slope * slope - 2 * double_y) % _P
    new_y = (slope * (double_y - new_x) - 8 * yy * yy) % _P
    new_z = 2 * y * z % _P
    return (new_x, new_y, new_z)


def _jacobian_add_mixed(
    point: tuple[int, int, int], affine_x: int, affine_y: int
) -> tuple[int, int, int]:
    x, y, z = point
    if z == 0:
        return (affine_x, affine_y, 1)
    zz = z * z % _P
    u2 = affine_x * zz % _P
    s2 = affine_y * z * zz % _P
    h = (u2 - x) % _P
    r = (s2 - y) % _P
    if h == 0:
        return _jacobian_double(point) if r == 0 else (0, 1, 0)
    hh = h * h % _P
    hhh = h * hh % _P
    v = x * hh % _P
    new_x = (r * r - hhh - 2 * v) % _P
    new_y = (r * (v - new_x) - y * hhh) % _P
    new_z = z * h % _P
    return (new_x, new_y, new_z)


def _jacobian_to_affine(point: tuple[int, int, int]) -> tuple[int, int] | None:
    x, y, z = point
    if z == 0:
        return None
    inverse = pow(z, _P - 2, _P)
    inverse_squared = inverse * inverse % _P
    return x * inverse_squared % _P, y * inverse_squared * inverse % _P


def p256_scalar_mult(scalar: int, point: tuple[int, int] | None = None) -> tuple[int, int] | None:
    """纯 Python 的 P-256 标量乘法；返回仿射点，零元返回 ``None``。"""
    base = _G if point is None else point
    if not _is_on_curve(base):
        raise CryptoError("P-256 公钥点不在曲线上")
    scalar %= _N
    if scalar == 0:
        return None
    result = (0, 1, 0)
    for bit in bin(scalar)[2:]:
        result = _jacobian_double(result)
        if bit == "1":
            result = _jacobian_add_mixed(result, base[0], base[1])
    return _jacobian_to_affine(result)


def _encode_point(point: tuple[int, int]) -> bytes:
    return b"\x04" + point[0].to_bytes(32, "big") + point[1].to_bytes(32, "big")


def _decode_point(data: bytes) -> tuple[int, int]:
    if len(data) != 65 or data[0] != 4:
        raise CryptoError("仅接受未压缩的 P-256 公钥点")
    point = (int.from_bytes(data[1:33], "big"), int.from_bytes(data[33:], "big"))
    if not _is_on_curve(point):
        raise CryptoError("P-256 公钥点无效")
    return point


def p256_generate_keypair() -> tuple[int, str]:
    """生成临时 P-256 密钥；返回 (私钥整数, SPKI 的 Base64 文本)。"""
    private = secrets.randbelow(_N - 1) + 1
    public = p256_scalar_mult(private)
    if public is None:
        raise CryptoError("P-256 密钥生成失败")
    return private, base64.b64encode(_P256_SPKI_PREFIX + _encode_point(public)).decode("ascii")


def p256_point_from_spki(spki_b64: str) -> tuple[int, int]:
    """解析 Base64 的 P-256 SubjectPublicKeyInfo。"""
    try:
        raw = base64.b64decode(spki_b64.encode("ascii"), validate=True)
    except (ValueError, binascii.Error) as exc:
        raise CryptoError("P-256 公钥 Base64 无效") from exc
    if len(raw) != len(_P256_SPKI_PREFIX) + 65 or not raw.startswith(_P256_SPKI_PREFIX):
        raise CryptoError("P-256 公钥 SPKI 格式无效")
    return _decode_point(raw[len(_P256_SPKI_PREFIX) :])


def p256_shared_secret(private_scalar: int, peer_spki_b64: str) -> bytes:
    """返回 ECDH 的原始共享秘密：公钥点的 32 字节 x 坐标。"""
    if not 1 <= private_scalar < _N:
        raise CryptoError("P-256 私钥无效")
    peer = p256_point_from_spki(peer_spki_b64)
    shared = p256_scalar_mult(private_scalar, peer)
    if shared is None:
        raise CryptoError("P-256 共享秘密无效")
    return shared[0].to_bytes(32, "big")


def derive_ticket_key(private_scalar: int, peer_spki_b64: str) -> bytes:
    """官方登录态交换使用 SHA-256(raw ECDH secret) 作为 AES-256-GCM 密钥。"""
    return hashlib.sha256(p256_shared_secret(private_scalar, peer_spki_b64)).digest()
