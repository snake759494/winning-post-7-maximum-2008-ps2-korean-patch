# -*- coding: utf-8 -*-
"""말 이름 한글화: 해독 함수(0x1EF620) 확장 + DB 이름 칸 기록.

새 코드:
  0xC6~0xF3 (46) : 1바이트 한글 → T1[code-0xC6] (u16 SJIS)
  0xF4~0xFC (9)  : 2바이트 한글 → 선두 = L[code-0xF4] (0x82, 0x88~0x8F), 뒷바이트 = 다음 바이트
  0xB6~0xC5      : 원래 값(第一二…拾☆) → T0 표
기존 0xB6~0xC5 분기 사슬(0x1EF860~0x1EFA54, 504바이트) 자리에 새 코드와 표를 넣는다.
"""
import os, struct, sys, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ko, horses

BV, BF = 0x100000, 0x80
START, END, OUT = 0x1EF860, 0x1EFA58, 0x1EFA58
T0_VALUES = [0x91e6, 0x88ea, 0x93f1, 0x8e4f, 0x8e6c, 0x8cdc, 0x985a, 0x8eb5, 0x94aa, 0x8be3, 0x8f5c, 0x88eb,
             0x93f3, 0x8e51, 0x8f45, 0x8199]
KEEP_KANJI = '第一二三四五六七八九十壱弐参拾'
N1 = 46
ONE0 = 0xC6
LEAD0 = 0xF4
LEADS = [0x82, 0x88, 0x89, 0x8A, 0x8B, 0x8C, 0x8D, 0x8E, 0x8F]
SPACE = 0x9F

# ---- 아주 작은 MIPS 어셈블러
R = {'zero': 0, 'v0': 2, 'v1': 3, 'a0': 4, 'a1': 5, 'a2': 6, 's0': 16, 's1': 17, 'sp': 29}


def I(op, rs, rt, imm):
    return (op << 26) | (R[rs] << 21) | (R[rt] << 16) | (imm & 0xFFFF)


def sltiu(rt, rs, imm): return I(0x0B, rs, rt, imm)
def addiu(rt, rs, imm): return I(0x09, rs, rt, imm)
def lui(rt, imm): return I(0x0F, 'zero', rt, imm)
def lhu(rt, off, rs): return I(0x25, rs, rt, off)
def lbu(rt, off, rs): return I(0x24, rs, rt, off)
def sb(rt, off, rs): return I(0x28, rs, rt, off)
def sw(rt, off, rs): return I(0x2B, rs, rt, off)
def lw(rt, off, rs): return I(0x23, rs, rt, off)
def subu(rd, rs, rt): return (R[rs] << 21) | (R[rt] << 16) | (R[rd] << 11) | 0x23
def andi(rt, rs, imm): return I(0x0C, rs, rt, imm)
def srl(rd, rt, sa): return (R[rt] << 16) | (R[rd] << 11) | (sa << 6) | 2
def sll(rd, rt, sa): return (R[rt] << 16) | (R[rd] << 11) | (sa << 6)
def addu(rd, rs, rt): return (R[rs] << 21) | (R[rt] << 16) | (R[rd] << 11) | 0x21
def or_(rd, rs, rt): return (R[rs] << 21) | (R[rt] << 16) | (R[rd] << 11) | 0x25
NOP = 0


def assemble(t1_codes):
    """새 코드 바이트(START 에 둠). 라벨은 2패스로."""
    prog = []  # ('ins', word) | ('br', op, rs, label) | ('label', name) | ('la', reg, label)

    def ins(w): prog.append(('ins', w))
    def br(op, rs, lab): prog.append(('br', op, rs, lab))
    def label(n): prog.append(('label', n))
    def la(reg, lab): prog.append(('la', reg, lab))
    # v0 = 코드, s1 = 입력 위치, v1 = 기본값
    ins(sltiu('a0', 'v0', 0xB6)); br(5, 'a0', 'OUT'); ins(NOP)
    ins(sltiu('a0', 'v0', 0xC6)); br(4, 'a0', 'HAN'); ins(NOP)
    la('a0', 'T0'); ins(addiu('a1', 'v0', -0xB6)); ins(sll('a1', 'a1', 1)); ins(addu('a0', 'a0', 'a1'))
    ins(lhu('v1', 0, 'a0')); br(4, 'zero', 'OUT'); ins(NOP)
    label('HAN')
    ins(sltiu('a0', 'v0', LEAD0)); br(4, 'a0', 'TWO'); ins(NOP)
    la('a0', 'T1'); ins(addiu('a1', 'v0', -ONE0)); ins(sll('a1', 'a1', 1)); ins(addu('a0', 'a0', 'a1'))
    ins(lhu('v1', 0, 'a0')); br(4, 'zero', 'OUT'); ins(NOP)
    label('TWO')
    ins(sltiu('a0', 'v0', LEAD0 + len(LEADS))); br(4, 'a0', 'OUT'); ins(NOP)
    la('a0', 'TL'); ins(addiu('a1', 'v0', -LEAD0)); ins(addu('a0', 'a0', 'a1')); ins(lbu('a0', 0, 'a0'))
    # 뒷바이트 저장값 s: 원래 t = s+0x3F (s<0xC6) 또는 s+0x3F-0x24 (s>=0xC6). A2~C5(표식 바이트로 걸러지는 범위)를 피함
    ins(sll('a0', 'a0', 8)); ins(lbu('a1', 1, 's1')); br(4, 'a1', 'OUT'); ins(NOP)
    ins(sltiu('v0', 'a1', 0xC6)); br(5, 'v0', 'TR'); ins(addiu('a1', 'a1', 0x3F))
    ins(addiu('a1', 'a1', -0x24))
    label('TR')
    ins(addiu('s1', 's1', 1)); ins(or_('v1', 'a0', 'a1'))
    label('OUT')
    prog.append(('jout',)); ins(NOP)
    # 표
    data = []
    t0 = b''.join(struct.pack('<H', v) for v in T0_VALUES)
    t1 = b''.join(struct.pack('<H', v) for v in t1_codes)
    tl = bytes(LEADS)
    # 주소 계산
    n_ins = sum(1 if p[0] in ('ins', 'br', 'jout') else (2 if p[0] == 'la' else 0) for p in prog)
    code_end = START + 4 * n_ins
    addr = {'T0': code_end}
    addr['T1'] = addr['T0'] + len(t0)
    addr['TL'] = addr['T1'] + len(t1)
    total_end = addr['TL'] + len(tl)
    if total_end > END:
        raise ValueError('공간 부족 %x > %x' % (total_end, END))
    pc = START
    for p in prog:
        if p[0] == 'label':
            addr[p[1]] = pc
        elif p[0] == 'la':
            pc += 8
        else:
            pc += 4
    out = bytearray()
    pc = START
    for p in prog:
        if p[0] == 'label':
            continue
        if p[0] == 'ins':
            out += struct.pack('<I', p[1]); pc += 4
        elif p[0] == 'br':
            off = (addr[p[3]] - (pc + 4)) // 4
            out += struct.pack('<I', I(p[1], p[2], 'zero', off)); pc += 4
        elif p[0] == 'jout':
            off = (OUT - (pc + 4)) // 4
            out += struct.pack('<I', I(4, 'zero', 'zero', off)); pc += 4
        elif p[0] == 'la':
            a = addr[p[2]]
            hi = (a + 0x8000) >> 16; lo = a & 0xFFFF
            out += struct.pack('<I', lui(p[1], hi)) + struct.pack('<I', addiu(p[1], p[1], lo)); pc += 8
    global TABLES
    TABLES = {k: addr[k] for k in ('T0', 'T1', 'TL')}
    out += t0 + t1 + tl
    out += b'\0' * (END - START - len(out))
    return bytes(out)


def trail_enc(t):
    s = t - 0x3F
    if s >= 0xA2:
        s += 0x24
    assert 1 <= s <= 0xFF and not (0xA2 <= s <= 0xC5)
    return s


def name_syllables(ko_names):
    c = collections.Counter()
    for s in ko_names:
        c.update(ch for ch in s if '가' <= ch <= '힣')
    return c


class Encoder:
    def __init__(self, cm, freq):
        self.cm = cm
        fp = os.path.join(horses.R, 'work', 'trans', 'horse_one.json')
        if os.path.exists(fp):
            self.one = sorted(json.load(open(fp, encoding='utf-8')))[:N1]
        else:
            self.one = [s for s, _ in freq.most_common(N1)]
        self.one_idx = {s: i for i, s in enumerate(self.one)}

    def sjis(self, ch):
        if ch in self.cm['hira']:
            return ko.HIRA_CODE[self.cm['hira'][ch]]
        return self.cm['kanji'][ch]

    def t1_codes(self):
        out = [self.sjis(s) for s in self.one]
        return out + [0x8140] * (N1 - len(out))

    def encode(self, s):
        b = bytearray()
        for ch in s:
            if ch == ' ':
                b.append(SPACE)
            elif ch in self.one_idx:
                b.append(ONE0 + self.one_idx[ch])
            elif '가' <= ch <= '힣':
                code = self.sjis(ch)
                lead = code >> 8
                if lead not in LEADS:
                    raise ValueError('선두 %x 미지원 %s' % (lead, ch))
                b.append(LEAD0 + LEADS.index(lead)); b.append(trail_enc(code & 0xFF))
            else:
                raise ValueError('지원 안 하는 글자 %r' % ch)
        return bytes(b)

    def fit(self, s, lim=9):
        """lim 바이트 이하로, 공백 없이(목록 화면 해독에서 공백 뒤 2바이트 글자가 어긋남) → None"""
        for cand in (s.replace(' ', ''),):
            e = self.encode(cand)
            if len(e) <= lim:
                return e
        return None


# ---- 역변환(SJIS → 말 이름 코드, 0x1EF130): 이름 입력 화면에서 확정할 때 쓰임.
# 원래는 第一…拾☆ 16자를 비교 사슬(0x1EF2F8~0x1EF4CC)로만 처리 → 한글은 모름(이름이 깨짐).
# 그 자리에 T0/T1/TL 표(해독 함수 쪽 표 재사용) 검색으로 바꾼다. v1=SJIS 코드, s0=출력 위치.
ENC_START, ENC_END = 0x1EF2F8, 0x1EF4D0


def assemble_enc():
    T = TABLES
    prog = []
    def ins(w): prog.append(('ins', w))
    def br(op, rs, rt, lab): prog.append(('br', op, rs, rt, lab))
    def label(n): prog.append(('label', n))
    def la(reg, a):
        ins(lui(reg, (a + 0x8000) >> 16)); ins(addiu(reg, reg, a & 0xFFFF))
    for tab, n, lab in (('T0', 16, 'F0'), ('T1', N1, 'F1')):
        la('a0', T[tab]); ins(addiu('a1', 'zero', 0))
        label('L' + tab)
        ins(lhu('a2', 0, 'a0')); br(4, 'a2', 'v1', lab); ins(NOP)
        ins(addiu('a1', 'a1', 1)); ins(sltiu('a2', 'a1', n)); br(5, 'a2', 'zero', 'L' + tab); ins(addiu('a0', 'a0', 2))
    ins(srl('a2', 'v1', 8))
    la('a0', T['TL']); ins(addiu('a1', 'zero', 0))
    label('LTL')
    ins(lbu('v0', 0, 'a0')); br(4, 'v0', 'a2', 'F2'); ins(NOP)
    ins(addiu('a1', 'a1', 1)); ins(sltiu('v0', 'a1', len(LEADS))); br(5, 'v0', 'zero', 'LTL'); ins(addiu('a0', 'a0', 1))
    br(4, 'zero', 'zero', 'END'); ins(NOP)
    label('F0'); ins(addiu('a1', 'a1', 0xB6)); br(4, 'zero', 'zero', 'END'); ins(sb('a1', 0, 's0'))
    label('F1'); ins(addiu('a1', 'a1', ONE0)); br(4, 'zero', 'zero', 'END'); ins(sb('a1', 0, 's0'))
    # 이름 칸 9바이트: 시작 위치(0x28(sp)에 저장)부터 8바이트째 이후면 2바이트 음절은 넣지 않음(반쪽 방지)
    label('F2'); ins(lw('a2', 0x28, 'sp')); ins(subu('a2', 's0', 'a2')); ins(sltiu('a2', 'a2', 8)); br(5, 'a2', 'zero', 'F2OK'); ins(NOP)
    br(4, 'zero', 'zero', 'END'); ins(addiu('s0', 's0', -1))
    label('F2OK'); ins(addiu('a1', 'a1', LEAD0)); ins(sb('a1', 0, 's0'))
    ins(andi('a2', 'v1', 0xFF)); ins(addiu('a2', 'a2', -0x3F)); ins(sltiu('v0', 'a2', 0xA2)); br(5, 'v0', 'zero', 'T'); ins(NOP)
    ins(addiu('a2', 'a2', 0x24))
    label('T'); ins(sb('a2', 1, 's0')); ins(addiu('s0', 's0', 1))
    label('END')
    br(4, 'zero', 'zero', 'END2'); ins(NOP)
    # 진입부 0x1EF140 의 move s1,a0 를 j TRAMP 로 바꿔 여기서 시작 위치(a1) 저장
    label('TRAMP'); ins(addu('s1', 'a0', 'zero')); ins(sw('a1', 0x28, 'sp')); prog.append(('j', 0x1EF148)); ins(NOP)
    label('END2')
    addr = {}; pc = ENC_START
    for p in prog:
        if p[0] == 'label': addr[p[1]] = pc
        else: pc += 4
    addr['END'] = pc
    if pc > ENC_END:
        raise ValueError('역변환 공간 부족 %x' % pc)
    global ENC_TRAMP
    ENC_TRAMP = addr['TRAMP']
    out = bytearray(); pc = ENC_START
    for p in prog:
        if p[0] == 'label': continue
        if p[0] == 'ins': w = p[1]
        elif p[0] == 'j': w = (2 << 26) | ((p[1] >> 2) & 0x3FFFFFF)
        else:
            off = (addr[p[4]] - (pc + 4)) // 4
            w = (p[1] << 26) | (R[p[2]] << 21) | (R[p[3]] << 16) | (off & 0xFFFF)
        out += struct.pack('<I', w); pc += 4
    # 남는 자리는 nop (END 이후 0x1EF4D0 의 원래 b 0x1EF5F8 로 이어짐)
    out += b'\0' * (ENC_END - ENC_START - len(out))
    return bytes(out)
