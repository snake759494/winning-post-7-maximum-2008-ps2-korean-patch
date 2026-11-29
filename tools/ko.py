# -*- coding: utf-8 -*-
"""한글 인코딩 / 글리프 칸 배정.

- 한자 칸: SJIS 제1수준 0x889F~0x9872 (글리프 289~3253, 2,965칸) → 한글 음절(2바이트)
- 히라가나 칸: 반각 바이트 A6~AF, B1~DD (55개) 가 MSG 해석기 H모드에서 0x82xx 히라가나로 바뀜
  → 이 칸에 최빈 음절을 넣으면 MSG 안에서는 1바이트로 쓸 수 있다(그 밖에서는 0x82xx 2바이트).
배정표는 work/charmap.json 에 저장: {"hira": {음절: 바이트}, "kanji": {음절: 코드}}
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
CHARMAP = os.path.join(ROOT, 'work', 'charmap.json')

# 반각 바이트 → 히라가나 SJIS (ELF 0x543C0A 표로 계산, H모드)
HIRA_BYTES = list(range(0xA6, 0xB0)) + list(range(0xB1, 0xDE))
_HIRA = 'をぁぃぅぇぉゃゅょっあいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん'
HIRA_CODE = {b: int.from_bytes(_HIRA[i].encode('cp932'), 'big') for i, b in enumerate(HIRA_BYTES)}

ROW_BASE = [0, 0, 58, 203, 289, 289, 289, 289, 289, 383, 571, 759, 947, 1135, 1323, 1511, 1699, 1887, 2075, 2263,
            2451, 2639, 2827, 3015, 3203]
ROW82 = None


def kanji_codes():
    """제1수준 한자 코드(글리프 순)"""
    out = []
    for c in range(0x889F, 0x9873):
        t = c & 0xFF
        if t < 0x40 or t == 0x7F or t > 0xFC:
            continue
        if (c >> 8) == 0x88 and c < 0x889F:
            continue
        out.append(c)
    return out


KANJI_CODES = kanji_codes()
assert len(KANJI_CODES) == 2965


def glyph_index(code):
    L, t = code >> 8, code & 0xFF
    if 0x889F <= code <= 0x9872:
        if L == 0x88:
            return 289 + (code - 0x889F)
        return ROW_BASE[L - 0x80] + (t - 0x40 - (1 if t >= 0x80 else 0))
    if L == 0x82:
        lst = row82()
        return 58 + lst.index(code)
    raise ValueError(hex(code))


def row82():
    global ROW82
    if ROW82 is None:
        import struct
        e = open(os.path.join(ROOT, 'work', 'orig', 'SLPM_669.50'), 'rb').read()
        o = 0x5385E0 - 0x100000 + 0x80
        L = []
        while True:
            c = struct.unpack_from('<H', e, o + 2 * len(L))[0]
            if c == 0xFFFF:
                break
            L.append(c)
        ROW82 = L
    return ROW82


def ksx1001():
    out = []
    for hi in range(0xB0, 0xC9):
        for lo in range(0xA1, 0xFF):
            try:
                out.append(bytes([hi, lo]).decode('cp949'))
            except UnicodeDecodeError:
                pass
    return out


def make_charmap(freq, keep_kanji=(), first=()):
    """freq: {음절: 빈도}. 상위 55 → 히라가나 칸, 한자 칸에는 KS X 1001 전 음절(+번역에 쓰인 음절, 히라가나 칸 음절도 중복)을
    가나다순으로 배정(이름 입력 키보드의 자음별 음절 목록이 코드 순서대로 나오게).
    first(말 이름 음절)는 말 이름 코드가 표현할 수 있는 선두 0x88~0x8F 영역(A)에 있어야 하므로,
    A = first ∪ (나머지 중 가나다순 앞쪽), B = 나머지. 각 영역 안은 가나다순."""
    syl = sorted(freq, key=lambda s: (-freq[s], s))
    hira = {s: HIRA_BYTES[i] for i, s in enumerate(syl[:55])}
    keep = {int.from_bytes(k.encode('cp932'), 'big') for k in keep_kanji}
    slots = [c for c in KANJI_CODES if c not in keep]
    slots_a = [c for c in slots if (c >> 8) <= 0x8F]
    slots_b = [c for c in slots if (c >> 8) > 0x8F]
    allsyl = sorted(set(freq) | set(ksx1001()))
    if len(allsyl) > len(slots):
        raise ValueError('한자 칸 부족 %d > %d' % (len(allsyl), len(slots)))
    fs = set(first)
    a = set(s for s in allsyl if s in fs)
    for s in allsyl:
        if len(a) >= len(slots_a):
            break
        a.add(s)
    if len(a) > len(slots_a):
        raise ValueError('A 영역 부족 %d > %d' % (len(a), len(slots_a)))
    la = sorted(a)
    lb = sorted(s for s in allsyl if s not in a)
    kanji = {s: slots_a[i] for i, s in enumerate(la)}
    kanji.update({s: slots_b[i] for i, s in enumerate(lb)})
    return {'hira': hira, 'kanji': kanji}


_cm = None


def charmap():
    global _cm
    if _cm is None:
        _cm = json.load(open(CHARMAP, encoding='utf-8'))
    return _cm


def set_charmap(cm):
    global _cm
    _cm = cm


# 한글이 아닌 문자 → SJIS 대체
FW = {' ': ' ', '·': '・', '~': '～', '-': '－'}


def enc_char(ch, compact):
    cm = charmap()
    if ch in cm['hira']:
        b = cm['hira'][ch]
        return bytes([b]) if compact else HIRA_CODE[b].to_bytes(2, 'big')
    if ch in cm['kanji']:
        return cm['kanji'][ch].to_bytes(2, 'big')
    if '가' <= ch <= '힣':
        raise KeyError('배정되지 않은 음절 %s' % ch)
    if ch == '~':
        return '～'.encode('cp932')  # 반각 ~ 는 게임 글꼴에서 @ 모양으로 나옴
    if ord(ch) < 0x80:
        return ch.encode('ascii')
    try:
        return ch.encode('cp932')
    except UnicodeEncodeError:
        raise KeyError('인코딩 불가 문자 %r' % ch)


def encode(s, compact=False):
    """한국어 문자열 → 게임 바이트. compact=True 는 MSG 전용(히라가나 칸 1바이트)."""
    return b''.join(enc_char(c, compact) for c in s)
