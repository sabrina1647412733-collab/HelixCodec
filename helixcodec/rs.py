"""Pure-Python GF(2^8) Reed-Solomon codec (primitive polynomial 0x11d) for DNA oligo error correction.

Supports arbitrary even parity length `nsym` (corrects up to `nsym // 2` byte errors per codeword).
Implemented transparently without opaque C bindings for reproducible bio-computing research.
"""
from __future__ import annotations

PRIM = 0x11D
EXP = [0] * 512
LOG = [0] * 256

_x = 1
for _i in range(255):
    EXP[_i] = _x
    LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= PRIM
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return EXP[LOG[a] + LOG[b]]


def gf_div(a: int, b: int) -> int:
    if b == 0:
        raise ZeroDivisionError("GF(256) division by zero")
    if a == 0:
        return 0
    return EXP[(LOG[a] + 255 - LOG[b]) % 255]


def gf_pow(a: int, power: int) -> int:
    return EXP[(LOG[a] * power) % 255] if a else (1 if power == 0 else 0)


def gf_inv(a: int) -> int:
    return EXP[255 - LOG[a]]


def poly_scale(p: list[int], x: int) -> list[int]:
    return [gf_mul(c, x) for c in p]


def poly_add(p: list[int], q: list[int]) -> list[int]:
    res = [0] * max(len(p), len(q))
    for i, c in enumerate(p):
        res[i + len(res) - len(p)] ^= c
    for i, c in enumerate(q):
        res[i + len(res) - len(q)] ^= c
    return res


def poly_mul(p: list[int], q: list[int]) -> list[int]:
    res = [0] * (len(p) + len(q) - 1)
    for j, cj in enumerate(q):
        for i, ci in enumerate(p):
            res[i + j] ^= gf_mul(ci, cj)
    return res


def poly_eval(p: list[int], x: int) -> int:
    y = p[0]
    for c in p[1:]:
        y = gf_mul(y, x) ^ c
    return y


def rs_generator_poly(nsym: int) -> list[int]:
    g = [1]
    for i in range(nsym):
        g = poly_mul(g, [1, gf_pow(2, i)])
    return g


def rs_encode(data: bytes, nsym: int) -> bytes:
    if nsym <= 0:
        return data
    if len(data) + nsym > 255:
        raise ValueError("RS codeword exceeds 255 bytes")
    gen = rs_generator_poly(nsym)
    msg_out = list(data) + [0] * nsym
    for i in range(len(data)):
        coef = msg_out[i]
        if coef != 0:
            for j in range(1, len(gen)):
                msg_out[i + j] ^= gf_mul(gen[j], coef)
    return bytes(list(data) + msg_out[len(data):])


def _syndromes(msg: list[int], nsym: int) -> list[int]:
    return [0] + [poly_eval(msg, gf_pow(2, i)) for i in range(nsym)]


def _berlekamp_massey(synd: list[int], nsym: int) -> list[int]:
    err_loc = [1]
    old_loc = [1]
    for i in range(nsym):
        delta = synd[i + 1]
        for j in range(1, len(err_loc)):
            delta ^= gf_mul(err_loc[-(j + 1)], synd[i + 1 - j])
        old_loc.append(0)
        if delta != 0:
            if len(old_loc) > len(err_loc):
                new_loc = poly_scale(old_loc, delta)
                old_loc = poly_scale(err_loc, gf_inv(delta))
                err_loc = new_loc
            err_loc = poly_add(err_loc, poly_scale(old_loc, delta))
    while len(err_loc) > 1 and err_loc[0] == 0:
        err_loc.pop(0)
    if len(err_loc) - 1 > nsym // 2:
        raise ValueError("Too many errors to correct")
    return err_loc


def _find_errors(err_loc: list[int], n: int) -> list[int]:
    errs = len(err_loc) - 1
    pos = []
    for i in range(n):
        if poly_eval(err_loc, gf_inv(gf_pow(2, i))) == 0:
            pos.append(n - 1 - i)
    if len(pos) != errs:
        raise ValueError("Could not locate all errors")
    return pos


def _correct_errors(msg: list[int], synd: list[int], pos: list[int]) -> list[int]:
    coef_pos = [len(msg) - 1 - p for p in pos]
    err_loc = [1]
    for cp in coef_pos:
        err_loc = poly_mul(err_loc, [gf_pow(2, cp), 1])
    err_eval = poly_mul(synd[1:][::-1], err_loc)[-(len(err_loc) - 1):]
    x_list = [gf_pow(2, cp) for cp in coef_pos]
    out = list(msg)
    for i, xi in enumerate(x_list):
        xi_inv = gf_inv(xi)
        denom = 1
        for j, xj in enumerate(x_list):
            if j != i:
                denom = gf_mul(denom, 1 ^ gf_mul(xi_inv, xj))
        y = poly_eval(err_eval, xi_inv)
        out[pos[i]] ^= gf_div(y, denom)
    return out


def rs_decode(codeword: bytes, nsym: int) -> tuple[bytes, int]:
    """Decode RS codeword. Returns (payload_bytes, num_corrected_bytes). Raises ValueError on uncorrectable errors."""
    if nsym <= 0:
        return codeword, 0
    if len(codeword) <= nsym or len(codeword) > 255:
        raise ValueError("Invalid RS codeword length")
    msg = list(codeword)
    synd = _syndromes(msg, nsym)
    if max(synd) == 0:
        return bytes(msg[:-nsym]), 0
    err_loc = _berlekamp_massey(synd, nsym)
    pos = _find_errors(err_loc, len(msg))
    corrected = _correct_errors(msg, synd, pos)
    if max(_syndromes(corrected, nsym)) != 0:
        raise ValueError("RS verification failed after correction")
    return bytes(corrected[:-nsym]), len(pos)
