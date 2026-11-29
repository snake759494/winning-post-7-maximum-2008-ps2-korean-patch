# -*- coding: utf-8 -*-
"""실황 중계 문구 파일(WP7DATA 170) 파서/빌더.
구조: u16 오프셋[436] (파일 절대 위치). 0번 항목은 하위 표(u16 오프셋[437], 문구 위치).
나머지 항목·문구는 MSG 와 같은 바이트코드(전각 문자 사용, 05 05 05 로 끝).
단위 = 두 표가 가리키는 모든 위치(중복 제거, 정렬) — 각 단위는 다음 단위 시작까지."""
import struct, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

N_TOP = 436


def parse(d):
    top = list(struct.unpack_from('<%dH' % N_TOP, d, 0))
    sub_n = (top[1] - top[0]) // 2
    sub = list(struct.unpack_from('<%dH' % sub_n, d, top[0]))
    starts = sorted(set(top[1:] + sub))
    units = {}
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(d)
        units[s] = d[s:e]
    return top, sub, starts, units


def build(d, new_units):
    """new_units: {원래 시작위치: 새 bytes}"""
    top, sub, starts, units = parse(d)
    out = bytearray(d[:top[0]])  # 상위 표 자리(나중에 채움)
    out += b'\0' * (2 * len(sub))
    pos = {}
    for s in starts:
        pos[s] = len(out)
        out += new_units.get(s, units[s])
    if len(out) > 0xFFFF + 1:
        raise ValueError('170 크기 초과 %d' % len(out))
    ntop = [top[0]] + [pos[x] for x in top[1:]]
    struct.pack_into('<%dH' % N_TOP, out, 0, *ntop)
    struct.pack_into('<%dH' % len(sub), out, top[0], *[pos[x] for x in sub])
    return bytes(out)


def tokens(b):
    """170 전용: 02 xx = 코드(2바이트), 05 = 코드, 0A = 줄바꿈(텍스트), SJIS 2바이트/ASCII = 텍스트"""
    out = []
    i = 0

    def add(k, s, e):
        if out and out[-1][0] == k:
            out[-1] = (k, out[-1][1] + b[s:e])
        else:
            out.append((k, b[s:e]))
    while i < len(b):
        c = b[i]
        if c == 0x02:
            add('C', i, i + 2); i += 2
        elif c == 0x0A:
            add('T', i, i + 1); i += 1
        elif c < 0x20:
            add('C', i, i + 1); i += 1
        elif (0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC) and i + 1 < len(b):
            add('T', i, i + 2); i += 2
        else:
            add('T', i, i + 1); i += 1
    return out


def unit_lines(u):
    """단위 → [(문자열, 코드목록)] 줄; 줄 = 텍스트+02 코드 연속, 05 로 끝"""
    res = []
    cur = []
    for k, v in tokens(u):
        if k == 'T':
            cur.append(('t', v))
        else:
            j = 0
            while j < len(v):
                if v[j] == 0x02:
                    cur.append(('c', v[j:j + 2])); j += 2
                else:
                    if cur:
                        res.append(cur); cur = []
                    res.append([('s', v[j:j + 1])]); j += 1
    if cur:
        res.append(cur)
    return res
