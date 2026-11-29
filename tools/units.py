# -*- coding: utf-8 -*-
"""MSG 항목 ↔ 번역 단위(줄).

줄 = 텍스트 + 인라인 코드의 연속. 인라인 코드: 02(값 출력), 01 22(구분), 01 C/J(다른 메시지 출력),
ESC V/C 등. 인라인 코드는 {0},{1}… 자리표시로 바꾼다. 구조 코드(05 …, 01 R/S/M/F, 00)는 줄 경계.
ESC H/K/k(가나 모드)는 줄 문자열에서 빼고 일본어는 전각 가타카나/히라가나로 풀어 둔다.
"""
import re, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msg

JP = re.compile(r'[぀-ヿ一-鿿ｦ-ﾟ]')


def split_code(cb):
    """코드 조각(여러 명령이 붙어 있을 수 있음)을 명령 단위로 다시 나눈다."""
    p = msg.P(cb)
    out = []
    n = len(cb)
    while p.i < n:
        s = p.i
        b = cb[s]
        if b == 0x01:
            X = cb[s + 1]
            p.i += 2
            if X in (0x43, 0x4A):
                p.i += 2
            elif X in (0x52, 0x53):
                p.expr()
            elif X == 0x4D:
                p.i += 2
                p.expr()
            elif X == 0x46:
                v = p.peek(); p.i += 1
                if v == 0:
                    p.expr()
        elif b == 0x02:
            p.expr()
        elif b == 0x05:
            X = cb[s + 2]
            p.i += 3
            if X == 0x04:
                p.cond()
        else:
            p.i += 1
        out.append(cb[s:p.i])
    return out


def inline(c):
    if c[0] == 0x02:
        return True
    if c[0] == 0x01 and c[1] in (0x22, 0x43, 0x4A):
        return True
    return False


def split_text(tb):
    """텍스트 조각 → [('t', bytes) | ('esc', bytes)] ; ESC H/K/k 는 ('mode', ch)"""
    out = []
    i = 0
    cur = bytearray()
    while i < len(tb):
        c = tb[i]
        if c in (0x1A, 0x1B):
            x = tb[i + 1]
            if cur:
                out.append(('t', bytes(cur))); cur = bytearray()
            if c == 0x1B and chr(x) in 'HKk':
                out.append(('mode', chr(x)))
            else:
                out.append(('esc', tb[i:i + 2]))
            i += 2
            continue
        if (0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC) and i + 1 < len(tb) and tb[i + 1] >= 0x40:
            if tb[i + 1] == 0xA0:
                # 뒷바이트가 0xA0 인 한자: 예전 추출과 같은 자리표시 번호를 유지하려고 따로 떼되,
                # 표식 A0 00 → 빌드 때 번역문에서는 아무것도 내지 않고, 원문 그대로일 때는 A0 만 낸다.
                cur.append(c)
                out.append(('t', bytes(cur))); cur = bytearray()
                out.append(('esc', bytes([0xA0, 0x00])))
                i += 2
                continue
            cur += tb[i:i + 2]
            i += 2
            continue
        if c == 0xA0:
            if cur:
                out.append(('t', bytes(cur))); cur = bytearray()
            out.append(('esc', bytes([0xA0])))
            i += 1
            continue
        cur.append(c)
        i += 1
    if cur:
        out.append(('t', bytes(cur)))
    return out


def entry_lines(ent):
    """항목 → 요소 목록. 요소: ('S', 구조코드 bytes) | ('L', [부품...]).
    부품: ('t', 원바이트, 모드) | ('c', 인라인코드 bytes) | ('mode', ch)"""
    toks = msg.tokens(ent)
    els = []
    line = None
    for kind, bs in toks:
        if kind == 'T':
            if line is None:
                line = []; els.append(('L', line))
            for k, v in split_text(bs):
                line.append((k, v))
        else:
            for c in split_code(bs):
                if inline(c):
                    if line is None:
                        line = []; els.append(('L', line))
                    line.append(('c', c))
                else:
                    els.append(('S', c)); line = None
    return els


def line_to_str(parts, mode):
    """부품 → (번역용 문자열, 자리표시 코드 목록, 끝 모드)"""
    s = []
    codes = []
    for k, v in parts:
        if k == 't':
            t, mode = msg.decode_text(v, mode)
            s.append(t.replace('{', '｛').replace('}', '｝'))
        elif k == 'mode':
            mode = v
        elif v == bytes([0x01, 0x22]):
            continue  # 무동작 구분자: 번역문에서 뺀다(빌드 때 필요한 곳에 다시 넣음)
        else:
            s.append('{%d}' % len(codes)); codes.append(v)
    return ''.join(s), codes, mode


def has_jp(s):
    return bool(JP.search(s))
