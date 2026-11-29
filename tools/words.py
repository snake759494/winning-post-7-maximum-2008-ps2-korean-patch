# -*- coding: utf-8 -*-
"""말 이름 낱말 사전(WP7DATA 003): u16 N + u32 오프셋[2N] (가나 낱말, 영문 대응 교대) + 본문(끝 표시 없음)"""
import struct, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import horses
R = horses.R


def parse(d):
    n = struct.unpack_from('<H', d, 0)[0]
    t = struct.unpack_from('<%dI' % (2 * n), d, 2)
    base = 2 + 8 * n
    items = [d[base + t[i]:base + (t[i + 1] if i + 1 < 2 * n else len(d) - base)] for i in range(2 * n)]
    return n, items


def eng(b):
    s = ''
    for x in b:
        if 0x6b <= x <= 0x84: s += chr(x - 0x2a)
        elif 0x85 <= x <= 0x9e: s += chr(x - 0x24)
        elif x == 0x9f: s += ' '
        elif x == 0xa0: s += "'"
        elif x == 0xa1: s += '.'
        elif 0x61 <= x <= 0x6a: s += chr(x - 0x31)
        else: s += '?'
    return s


def build(d, new_kana):
    """new_kana: {낱말번호: bytes}"""
    n, items = parse(d)
    for k, b in new_kana.items():
        items[2 * k] = b
    offs = []; body = bytearray()
    for it in items:
        offs.append(len(body)); body += it
    out = struct.pack('<H', n) + struct.pack('<%dI' % (2 * n), *offs) + bytes(body)
    return out
