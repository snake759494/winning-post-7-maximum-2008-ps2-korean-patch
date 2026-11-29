# -*- coding: utf-8 -*-
"""WP7MSG.DAT 파서/빌더.

블록 오프셋 표: ELF 파일오프셋 0x44F250 (u32 x 60, 59블록 + 끝).
블록 = u16 개수 N + u16 오프셋[N] + 항목들. 메시지 ID = 블록*1000 + 번호.
블록 0 은 메모리 상주(0x29C0 바이트 고정 자리), 그 밖은 64KB 캐시.

항목 바이트코드(해석기 0x23CF10 / 제어 0x23D030 / 식 0x23CD40 / 항 0x2431F0 에서 확인):
  문장  : 텍스트(>=0x20, SJIS 2바이트, 반각가나) | ESC(1A/1B)+1 | 08/09/0A
          | 01 X  (C/J: +u16 메시지ID, R/S: +식, M: +02 T +식, F: +b[b==0이면 +식], 그 밖: 없음)
          | 02 ...  식(값 출력)
          | 05 05 X (X=04 이면 뒤에 조건)
          | 00 끝
  식    : 항 (03 op 항)*
  조건  : 비교 (06 op 비교)*,  비교 = 식 [04 op 식]
  항    : 02 T [필드(>=0x20 이면 1바이트)]   (T 범주 0~17)
          02 64/65 식 | 02 C9~CF | [%|숫자] 숫자* (최대 10) | 그 밖 1바이트
"""
import struct, os

TAB = 0x44F250
NBLK = 59


def blocks(elf, msg):
    offs = struct.unpack_from('<%dI' % (NBLK + 1), elf, TAB)
    out = []
    for i in range(NBLK):
        b = msg[offs[i]:offs[i + 1]]
        n = struct.unpack_from('<H', b, 0)[0]
        t = list(struct.unpack_from('<%dH' % n, b, 2))
        ents = []
        for k in range(n):
            s = t[k]
            e = t[k + 1] if k + 1 < n else len(b)
            ents.append(b[s:e])
        out.append(ents)
    return out


def build_block(ents, align=64):
    n = len(ents)
    hdr = 2 + 2 * n
    out = bytearray(struct.pack('<H', n))
    pos = hdr
    offs = []
    for e in ents:
        offs.append(pos)
        pos += len(e)
    if offs and offs[-1] > 0xFFFF:
        raise ValueError('u16 offset overflow')
    for o in offs:
        out += struct.pack('<H', o)
    for e in ents:
        out += e
    while len(out) % align:
        out.append(0)
    return bytes(out)


def tcat(T):
    if 1 <= T <= 0x3C:
        if T == 0x37:
            return 14
        if T < 0x37:
            r = [(1, 4), (4, 7), (7, 10), (10, 13), (13, 16), (16, 19), (19, 22), (22, 26), (26, 33), (33, 40), (40, 43),
                 (43, 48), (48, 51), (51, 55)]
            for c, (a, b) in enumerate(r):
                if a <= T < b:
                    return c
        return 15  # 0x38~0x3C
    if T == 0x3D:
        return 16
    if 0x3E <= T < 0x4B:
        return 17
    if T in (0x64, 0x65):
        return 18
    if 0xC9 <= T < 0xD0:
        return 19
    return None


class ParseError(Exception):
    pass


def isdig(b):
    return 0x30 <= b <= 0x39


def sjis_lead(b):
    return 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC


class P:
    def __init__(self, d):
        self.d = d
        self.i = 0

    def peek(self):
        return self.d[self.i] if self.i < len(self.d) else 0

    def term(self):
        d = self.d
        b = self.peek()
        if b == 0x02:
            T = d[self.i + 1]
            c = tcat(T)
            if c is None:
                raise ParseError('bad T %02x at %d' % (T, self.i))
            self.i += 2
            if c <= 17:
                if self.peek() >= 0x20:
                    self.i += 1
            elif c == 18:
                self.expr()
            return
        self.i += 1
        if b == 0x25 or isdig(b):
            k = 0
            while k < 10 and isdig(self.peek()):
                self.i += 1
                k += 1
            return
        raise ParseError('bad term %02x at %d' % (b, self.i - 1))

    def expr(self):
        self.term()
        while self.peek() == 0x03:
            self.i += 2
            self.term()

    def cmp(self):
        self.expr()
        if self.peek() == 0x04:
            self.i += 2
            self.expr()

    def cond(self):
        self.cmp()
        while self.peek() == 0x06:
            self.i += 2
            self.cmp()


def tokens(ent):
    """[('T', bytes) 텍스트 조각 | ('C', bytes) 코드 조각] — 이어 붙이면 원본과 같다."""
    p = P(ent)
    d = ent
    out = []

    def add(kind, s, e):
        if e <= s:
            return
        if out and out[-1][0] == kind:
            out[-1] = (kind, out[-1][1] + d[s:e])
        else:
            out.append((kind, d[s:e]))
    n = len(d)
    while p.i < n:
        s = p.i
        b = d[s]
        if b >= 0x20:
            if sjis_lead(b) and s + 1 < n and d[s + 1] >= 0x40:
                p.i += 2
            else:
                p.i += 1
            add('T', s, p.i)
        elif b in (0x1A, 0x1B):
            p.i += 2
            add('T', s, p.i)
        elif b in (0x08, 0x09, 0x0A):
            p.i += 1
            add('T', s, p.i)
        elif b == 0x01:
            X = d[s + 1]
            p.i += 2
            if X in (0x43, 0x4A):
                p.i += 2
            elif X in (0x52, 0x53):
                p.expr()
            elif X == 0x4D:
                if p.peek() != 0x02:
                    raise ParseError('M without 02 at %d' % s)
                p.i += 2
                p.expr()
            elif X == 0x46:
                v = p.peek()
                p.i += 1
                if v == 0:
                    p.expr()
            add('C', s, p.i)
        elif b == 0x02:
            p.expr()
            add('C', s, p.i)
        elif b == 0x05:
            if d[s + 1] != 0x05:
                raise ParseError('05 x at %d' % s)
            X = d[s + 2]
            p.i += 3
            if X == 0x04:
                p.cond()
            add('C', s, p.i)
        elif b == 0x00:
            p.i += 1
            add('C', s, p.i)
        else:
            raise ParseError('op %02x at %d' % (b, s))
    return out


# ---------------------------------------------------------------- 텍스트 <-> 유니코드
HW = '｡｢｣､･ｦｧｨｩｪｫｬｭｮｯｰｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝﾞﾟ'  # 0xA1~0xDF
import unicodedata as _ud


def _hw2fw_kata(ch):
    return _ud.normalize('NFKC', ch)


def _kata2hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' and c not in 'ヵヶ' else c for c in s)


def decode_text(b, mode='H'):
    """텍스트 조각 -> (유니코드, 끝 모드). 반각가나는 모드(H=히라/K=가타/k=반각)에 따라 변환.
    제어는 {ESC:x} {08} {09} 로 표기, 0A 는 \n."""
    out = []
    i = 0
    n = len(b)
    while i < n:
        c = b[i]
        if c in (0x1A, 0x1B):
            x = chr(b[i + 1])
            if x in 'HKk':
                mode = x
            out.append('{%s:%s}' % ('ESC' if c == 0x1B else 'ES2', x))
            i += 2
        elif c == 0x0A:
            out.append('\n'); i += 1
        elif c in (0x08, 0x09):
            out.append(chr(c)); i += 1
        elif 0xA1 <= c <= 0xDF:
            j = i + 1
            ch = HW[c - 0xA1]
            if j < n and b[j] in (0xDE, 0xDF) and c >= 0xA6:
                ch += HW[b[j] - 0xA1]; j += 1
            if mode == 'k' or c < 0xA6:
                s = ch if c >= 0xA6 else _ud.normalize('NFKC', ch)
            else:
                s = _ud.normalize('NFKC', ch)
                if mode == 'H':
                    s = _kata2hira(s)
            out.append(s); i = j
        elif sjis_lead(c) and i + 1 < n:
            try:
                out.append(b[i:i + 2].decode('cp932'))
            except UnicodeDecodeError:
                out.append('{%02X%02X}' % (c, b[i + 1]))
            i += 2
        else:
            out.append(chr(c)); i += 1
    return ''.join(out), mode
