# -*- coding: utf-8 -*-
"""말 이름(1바이트 가나 코드) DB.

이름 칸(코드 최대 9 + NUL, 10바이트):
  015/037 : 24바이트 레코드 × 4001, 이름 +0
  013/035 : 44바이트 레코드(계통 표), 이름 +0x1C
  078/080 : 16바이트 레코드, 이름 +0
코드: 1~0x56 = 가타카나(ァ..ヶ 순번), 0xFE = ー, 0x57~ 숫자/영문 등(외국마 영문 이름).
한글 확장(해독 함수 0x1EF620 패치): 0xC6~0xE5 = 1바이트 한글(표), 0xE6~0xF6 = SJIS 선두(−0x5E) + 뒷바이트.
"""
import os, sys
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
KATA = [chr(c) for c in range(0x30A1, 0x30F7)]
TABLES = [('015', 24, 0), ('037', 24, 0), ('013', 44, 0x1C), ('035', 44, 0x1C), ('078', 16, 0), ('080', 16, 0)]
NAMELEN = 10


def dec(b):
    out = []
    for x in b:
        if x == 0:
            break
        if x == 0xFE:
            out.append('ー')
        elif 1 <= x <= 0x56:
            out.append(KATA[x - 1])
        else:
            return None  # 가나 이름이 아님(영문 등)
    return ''.join(out)


def enc_kana(s):
    return bytes(0xFE if c == 'ー' else KATA.index(c) + 1 for c in s)


def scan():
    """[(파일, 오프셋, 가나이름)]"""
    out = []
    for f, rs, off in TABLES:
        d = open(os.path.join(R, 'work', 'data', f + '.bin'), 'rb').read()
        for i in range(0, len(d) - rs + 1, rs):
            raw = d[i + off:i + off + NAMELEN]
            if not raw or raw[0] == 0:
                continue
            nm = dec(raw)
            if nm and len(nm) >= 2 and nm[0] not in 'ァィゥェォッャュョヮーヵヶン':
                out.append((f, i + off, nm))
    return out


if __name__ == '__main__':
    r = scan()
    names = sorted(set(n for f, o, n in r))
    print(len(r), 'distinct', len(names))
    import collections
    print(collections.Counter(f for f, o, n in r))
    print(names[:30])
