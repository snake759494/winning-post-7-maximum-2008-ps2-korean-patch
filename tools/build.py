# -*- coding: utf-8 -*-
"""전체 빌드: 번역 결과 → 한글 ISO.

python tools/build.py [출력ISO]
 1) 번역 읽기(MSG·ELF·중계·경주명·경마장)  2) 한글 배정표(charmap) 생성
 3) WP7MSG.DAT / ELF / WP7DATA 서브파일(글꼴·경주명·경마장·중계·이름표) 생성  4) ISO 패치
"""
import collections, json, os, re, struct, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ko, msg, units, build_msg, build_elf, iso, wp7data, fontgen, comm, kana2hangul, horsepatch, horses, names, words

R = ko.ROOT
TR = os.path.join(R, 'translation')
SRC_ISO = os.path.join(R, 'Winning Post 7 Maximum 2008 (Japan).iso')
OUT_ISO = os.path.join(R, 'Winning Post 7 Maximum 2008 (Korean).iso')
JP = re.compile('[぀-ヺヽ-ヿ一-鿿ｦ-ﾟ]')
# 번역하면 안 되는 ELF 문자열(암호·이름 생성용 글자표)
ELF_SKIP = set(range(0x470A6C, 0x470B60)) | set(range(0x47A6BC, 0x47A7B0))


def log(*a):
    print(*a, flush=True)


def load_tsv(name):
    p = os.path.join(TR, 'out', name + '.tsv')
    if not os.path.exists(p):
        return {}
    out = {}
    for l in open(p, encoding='utf-8'):
        q = l.rstrip('\n').split('\t')
        if len(q) >= 2 and q[1].strip():
            out[q[0]] = q[1]
    return out


def outs(prefix):
    d = {}
    for f in sorted(os.listdir(os.path.join(TR, 'out'))):
        if re.fullmatch(prefix + r'\d\d\.tsv', f):
            d.update(load_tsv(f[:-4]))
    return d


def fix_text(s):
    """번역문 정규화: \\n → 줄바꿈, 전각 숫자/영문 → 반각 등"""
    s = s.replace('\\n', '\n')
    s = ''.join(chr(ord(c) - 0xFEE0) if '！' <= c <= '～' and c not in '（）～' else c for c in s)
    s = s.replace('　', ' ').replace('～', '~').replace('·', '・')
    return s


# ------------------------------------------------------------------ 번역 수집
def collect():
    t = {}
    # MSG
    uniq = json.load(open(os.path.join(R, 'work/trans/msg_uniq.json'), encoding='utf-8'))
    mo = outs('m')
    msg_tr = {}
    miss = 0
    for u in uniq:
        k = mo.get(u['key'])
        if k is None:
            miss += 1; continue
        k = fix_text(k)
        for i in u['ids']:
            msg_tr[i] = k
    log('MSG 번역 %d / 고유 %d (미번역 %d)' % (len(mo), len(uniq), miss))
    t['msg'] = msg_tr
    # ELF
    eo = outs('e')
    elf_tr = {}
    caps = {x['off']: x['cap'] for x in json.load(open(os.path.join(R, 'work/trans/elf_src.json'), encoding='utf-8'))}
    for k, v in eo.items():
        off = int(k[1:], 16)
        if off in ELF_SKIP or caps.get(off, 0) <= 3:
            continue  # 글자표·4바이트 데이터 조각은 건드리지 않음
        elf_tr[off] = fix_text(v)
    t['elf'] = elf_tr
    log('ELF 번역 %d' % len(elf_tr))
    # 중계
    cu = json.load(open(os.path.join(R, 'work/trans/comm_uniq.json'), encoding='utf-8'))
    co = outs('c')
    t['comm'] = {s: fix_text(co[k]) for s, k in cu.items() if k in co}
    log('중계 번역 %d / %d' % (len(t['comm']), len(cu)))
    # 경주명
    a = [l.rstrip('\n').split('\t') for l in open(os.path.join(TR, 'jobs/g_race.tsv'), encoding='utf-8')]
    ro = load_tsv('g_race')
    t['race'] = {x[1]: fix_text(ro[x[0]]) for x in a if x[0] in ro}
    # 경마장
    t['course'] = {}
    p = os.path.join(TR, 'data/074_course.tsv')
    if os.path.exists(p):
        for l in open(p, encoding='utf-8'):
            o, s, k = l.rstrip('\n').split('\t')
            t['course'][int(o)] = k
    return t


# ------------------------------------------------------------------ 중계(170)
def build_comm(d, tr):
    top, sub, starts, U = comm.parse(d)
    new = {}
    for s in starts:
        out = bytearray()
        changed = False
        for ln in comm.unit_lines(U[s]):
            if ln[0][0] == 's':
                out += ln[0][1]; continue
            txt = ''.join(v.decode('cp932') if k == 't' else '{%02X}' % v[1] for k, v in ln)
            if txt in tr and JP.search(txt):
                ko_s = tr[txt]
                for part in re.split(r'(\{[0-9A-F]{2}\})', ko_s):
                    if re.fullmatch(r'\{[0-9A-F]{2}\}', part):
                        out += bytes([0x02, int(part[1:3], 16)])
                    elif part:
                        out += build_msg.enc_text(part, False)
                changed = True
            else:
                for k, v in ln:
                    out += v
        if changed:
            new[s] = bytes(out)
    return comm.build(d, new)


# ------------------------------------------------------------------ 경주명(071)
def build_race(d, tr):
    n = 3994
    base = 2 * n
    offs = struct.unpack_from('<%dH' % n, d, 0)
    names = [d[base + o:].split(b'\0')[0] for o in offs]
    pool = bytearray()
    where = {}
    new_offs = []
    for b in names:
        s = b.decode('cp932')
        k = tr.get(s)
        enc = ko.encode(k, False) if k else b
        if enc not in where:
            where[enc] = len(pool)
            pool += enc + b'\0'
        new_offs.append(where[enc])
    if max(new_offs) > 0xFFFF:
        raise ValueError('071 오프셋 초과')
    out = struct.pack('<%dH' % n, *new_offs) + bytes(pool)
    if len(out) > len(d):
        raise ValueError('071 크기 초과 %d > %d' % (len(out), len(d)))
    return out + b'\0' * (len(d) - len(out))


# ------------------------------------------------------------------ 경마장(074)
def build_course(d, tr):
    b = bytearray(d)
    for o, k in tr.items():
        e = o
        while b[e] != 0:
            e += 1
        enc = ko.encode(k, False)
        old = e - o
        b[o:o + max(old, len(enc)) + 1] = enc + b'\0' * (max(old, len(enc)) + 1 - len(enc))
    return bytes(b)


# ------------------------------------------------------------------ 원문 키 해시
def jpkey(s):
    """공개 저장소의 인명·말 이름 보조 표는 일본어 원문 대신 이 해시를 키로 쓴다."""
    return hashlib.sha1(s.encode('utf-8')).hexdigest()[:16]


class HashDict(dict):
    """원문 키 또는 jpkey(원문) 키 어느 쪽으로 저장돼 있어도 원문으로 찾을 수 있는 사전"""
    def __contains__(self, k):
        return dict.__contains__(self, k) or dict.__contains__(self, jpkey(k))

    def __getitem__(self, k):
        return dict.__getitem__(self, k) if dict.__contains__(self, k) else dict.__getitem__(self, jpkey(k))

    def get(self, k, d=None):
        return self[k] if k in self else d


# ------------------------------------------------------------------ 이름 입력 키보드
# 원래: 가타카나/영숫자/한자(읽기 행 → 한자 목록)/히라가나 모드. 한자 칸이 곧 한글 칸이므로
# 한자 모드를 「자음 행(가 나 다 … 하) → 그 자음의 한글 음절 목록」으로 바꾼다.
#  - 목록 생성 함수(0x238830)를 새 코드로: 행마다 코드 구간 2개(A·B 영역), 비트맵으로 한글 칸만 고름
#  - 히라가나 낱자 표(0x569C58~)는 가타카나 표로 돌리고 그 자리에 비트맵·행 이름표를 둠
#  - 키보드를 열면 한글 모드가 먼저 나오게(기본 모드 3 → 2)
KB_F = lambda v: v - 0x100000 + 0x80
KB_HIRA0, KB_KATA0 = 0x569C58, 0x569998
KB_BM = 0x569C58            # 비트맵 408바이트: idx = (선두-0x88)*192 + (뒷바이트-0x40)
KB_LBL = 0x569DF0           # 행 이름표 14 × 8바이트
KB_ROWS = 0x543150          # 행 표: 행마다 (A시작, A끝, B시작, B끝) u16
KB_GRID_READ, KB_GRID_HIRA = 0x543900, 0x5435E0
KB_FUNC, KB_FUNC_END = 0x238830, 0x238938
CHO = '가나다라마바사아자차카타파하'
CHO_RANGE = [('가', '깋'), ('나', '닣'), ('다', '띻'), ('라', '맇'), ('마', '밓'), ('바', '삫'), ('사', '앃'),
             ('아', '잏'), ('자', '찧'), ('차', '칳'), ('카', '킿'), ('타', '팋'), ('파', '핗'), ('하', '힣')]


def _kb_code():
    T = {'zero': 0, 'at': 1, 'a0': 4, 't0': 8, 't1': 9, 't2': 10, 't3': 11, 't4': 12, 't5': 13, 't6': 14, 't7': 15,
         't8': 24, 't9': 25, 'ra': 31}
    def I(op, rs, rt, imm): return (op << 26) | (T[rs] << 21) | (T[rt] << 16) | (imm & 0xFFFF)
    def Rr(rs, rt, rd, fn, sa=0): return (T[rs] << 21) | (T[rt] << 16) | (T[rd] << 11) | (sa << 6) | fn
    hi = lambda v: ((v + 0x8000) >> 16) & 0xFFFF
    prog = [
        I(0x2B, 'a0', 'zero', 0x7EC),          # sw zero,0x7ec(a0)
        I(0x23, 'a0', 't0', 0x7F0),            # lw t0,0x7f0(a0)
        I(0x0F, 'zero', 't1', hi(KB_ROWS)),
        I(0x09, 't1', 't1', KB_ROWS),
        Rr('zero', 't0', 't0', 0, 3),          # sll t0,t0,3
        Rr('t0', 't1', 't0', 0x21),            # addu t0,t0,t1
        I(0x0F, 'zero', 't4', hi(KB_BM)),
        I(0x09, 't4', 't4', KB_BM),
        I(0x09, 'zero', 't9', 2),              # 구간 2개
        ('L', 'PAIR'),
        I(0x25, 't0', 't2', 0),                # lhu t2,0(t0)
        I(0x25, 't0', 't3', 2),                # lhu t3,2(t0)
        ('B', 4, 't2', 'zero', 'NEXTPAIR'),    # beq t2,zero
        0,
        ('L', 'LOOP'),
        Rr('t3', 't2', 'at', 0x2B),            # sltu at,t3,t2
        ('B', 5, 'at', 'zero', 'NEXTPAIR'),    # bne at,zero
        Rr('zero', 't2', 't5', 2, 8),          # srl t5,t2,8
        I(0x0C, 't2', 't6', 0xFF),             # andi t6,t2,0xff
        I(0x09, 't5', 't5', -0x88),
        Rr('zero', 't5', 't7', 0, 6),          # sll t7,t5,6
        Rr('zero', 't5', 't5', 0, 7),          # sll t5,t5,7
        Rr('t5', 't7', 't5', 0x21),            # addu t5,t5,t7
        I(0x09, 't6', 't6', -0x40),
        I(0x0B, 't6', 'at', 0xC0),             # sltiu at,t6,0xc0
        ('B', 4, 'at', 'zero', 'NEXT'),
        Rr('t5', 't6', 't5', 0x21),            # addu t5,t5,t6 (지연 슬롯)
        Rr('zero', 't5', 't7', 2, 3),          # srl t7,t5,3
        Rr('t7', 't4', 't7', 0x21),            # addu t7,t7,t4
        I(0x24, 't7', 't7', 0),                # lbu t7,0(t7)
        I(0x0C, 't5', 't5', 7),                # andi t5,t5,7
        Rr('t5', 't7', 't7', 6),               # srlv t7,t7,t5
        I(0x0C, 't7', 't7', 1),                # andi t7,t7,1
        ('B', 4, 't7', 'zero', 'NEXT'),
        0,
        I(0x23, 'a0', 't7', 0x7EC),            # lw t7,0x7ec(a0)
        Rr('zero', 't7', 't8', 0, 1),          # sll t8,t7,1
        Rr('t8', 'a0', 't8', 0x21),            # addu t8,t8,a0
        I(0x29, 't8', 't2', 0x33C),            # sh t2,0x33c(t8)
        I(0x09, 't7', 't7', 1),
        I(0x0B, 't7', 'at', 0x258),            # sltiu at,t7,600
        ('B', 4, 'at', 'zero', 'RET'),
        0,
        I(0x2B, 'a0', 't7', 0x7EC),            # sw t7,0x7ec(a0)
        ('L', 'NEXT'),
        I(0x09, 't2', 't2', 1),
        ('B', 4, 'zero', 'zero', 'LOOP'),
        I(0x0C, 't2', 't2', 0xFFFF),
        ('L', 'NEXTPAIR'),
        I(0x09, 't9', 't9', -1),
        ('B', 5, 't9', 'zero', 'PAIR'),
        I(0x09, 't0', 't0', 4),
        ('L', 'RET'),
        (T['ra'] << 21) | 8,                   # jr ra
        0,
    ]
    lab = {}; pc = KB_FUNC
    for x in prog:
        if isinstance(x, tuple) and x[0] == 'L':
            lab[x[1]] = pc
        else:
            pc += 4
    out = []; pc = KB_FUNC
    for x in prog:
        if isinstance(x, tuple) and x[0] == 'L':
            continue
        if isinstance(x, tuple):
            _, op, rs, rt, l = x
            x = I(op, rs, rt, (lab[l] - pc - 4) >> 2)
        out.append(x); pc += 4
    code = b''.join(struct.pack('<I', w) for w in out)
    assert len(code) <= KB_FUNC_END - KB_FUNC
    return code + bytes(KB_FUNC_END - KB_FUNC - len(code))


def keyboard(elf):
    b = bytearray(elf)
    cm = ko.charmap()
    # 1) 히라가나 칸을 가리키던 배치표 → 같은 소리의 가타카나 칸
    kata = {}
    for v in range(KB_KATA0, KB_HIRA0, 8):
        kata[bytes(b[KB_F(v):KB_F(v) + 2])] = v
    blank = struct.unpack_from('<I', b, KB_F(KB_GRID_READ) + 5 * 4)[0]
    for g in (KB_GRID_HIRA, KB_GRID_READ):
        for i in range(100):
            o = KB_F(g) + 4 * i
            p = struct.unpack_from('<I', b, o)[0]
            if KB_HIRA0 <= p < 0x569EF0:
                ch = bytes(b[KB_F(p):KB_F(p) + 2]).decode('cp932')
                kk = chr(ord(ch) + 0x60).encode('cp932') if 'ぁ' <= ch <= 'ゖ' else ch.encode('cp932')
                struct.pack_into('<I', b, o, kata.get(kk, blank))
    # 2) 비트맵 + 행 이름표 (히라가나 낱자 칸 자리)
    b[KB_F(KB_HIRA0):KB_F(0x569EF0)] = bytes(0x569EF0 - KB_HIRA0)
    bm = bytearray(408)
    for s, c in cm['kanji'].items():
        i = ((c >> 8) - 0x88) * 192 + (c & 0xFF) - 0x40
        bm[i >> 3] |= 1 << (i & 7)
    b[KB_F(KB_BM):KB_F(KB_BM) + 408] = bm
    for i, ch in enumerate(CHO):
        e = ko.encode(ch)
        b[KB_F(KB_LBL) + 8 * i:KB_F(KB_LBL) + 8 * i + len(e)] = e
    # 3) 읽기(자음) 격자: 0~2행 × 0~4열에 가~하, 나머지는 빈칸
    for i in range(100):
        r, c = divmod(i, 10)
        k = r * 5 + c if c < 5 and r < 3 else 99
        struct.pack_into('<I', b, KB_F(KB_GRID_READ) + 4 * i, KB_LBL + 8 * k if k < 14 else blank)
    # 4) 행 표: 자음별 A·B 영역 코드 구간
    rows = bytearray(40 * 8)
    for k, (lo, hi_) in enumerate(CHO_RANGE):
        codes = sorted(c for s, c in cm['kanji'].items() if lo <= s <= hi_)
        za = [c for c in codes if c >> 8 <= 0x8F]; zb = [c for c in codes if c >> 8 > 0x8F]
        prs = [(min(z), max(z)) for z in (za, zb) if z]
        prs += [(0, 0)] * (2 - len(prs))
        struct.pack_into('<4H', rows, 8 * k, *prs[0], *prs[1])
    b[KB_F(KB_ROWS):KB_F(KB_ROWS) + len(rows)] = rows
    # 5) 목록 생성 함수, 기본 모드
    b[KB_F(KB_FUNC):KB_F(KB_FUNC_END)] = _kb_code()
    # 전체 키보드 유형(0x238EC8): 모드 2, 왼쪽 탭 커서도 「한글」 탭(2)에서 시작
    assert struct.unpack_from('<I', b, KB_F(0x238EC8))[0] == 0x24030003
    ws = [0x24030002,              # addiu v1,zero,2
          0xAC83018C,              # sw v1,0x18c(a0)
          0xAC83019C,              # sw v1,0x19c(a0)
          0x8C830190,              # lw v1,0x190(a0)
          0x3463008F,              # ori v1,v1,0x8f
          0x10000000 | (((0x238FF0 - 0x238EDC - 4) >> 2) & 0xFFFF),  # b 0x238ff0
          0xAC830190]              # sw v1,0x190(a0)
    ws += [0] * ((0x238F10 - 0x238EC8) // 4 - len(ws))
    b[KB_F(0x238EC8):KB_F(0x238F10)] = b''.join(struct.pack('<I', w) for w in ws)
    return bytes(b)


# ------------------------------------------------------------------ 글자 집계 → charmap
def text_chars(t):
    msgc = collections.Counter()
    for v in t['msg'].values():
        msgc.update(c for c in v if '가' <= c <= '힣')
    other = collections.Counter()
    for dct in (t['elf'], t['comm'], t['race'], t['course']):
        for v in dct.values():
            other.update(c for c in v if '가' <= c <= '힣')
    return msgc, other


def keep_kanji_set():
    """번역 후에도 화면에 남는 한자(인명 표 등)"""
    keep = set()
    K = re.compile('[一-鿿]')
    for f in ('042', '043', '044', '045', '046', '048', '054', '057', '058', '059', '060', '061', '063', '069'):
        dd = open(os.path.join(R, 'work/data/%s.bin' % f), 'rb').read()
        for m in re.finditer(rb'(?:[\x88-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc])+', dd):
            try:
                keep |= set(K.findall(m.group().decode('cp932')))
            except UnicodeDecodeError:
                pass
    lv1 = set()
    for c in ko.KANJI_CODES:
        lv1.add(bytes([c >> 8, c & 255]).decode('cp932'))
    return keep & lv1


def main(out_iso=OUT_ISO):
    t = collect()
    msgc, other = text_chars(t)
    allc = msgc + other
    # 인명 표: 일본어 발음이 칸에 맞으면 그것, 아니면 한자음
    nmt = HashDict()
    for j in range(3):
        jp = os.path.join(TR, 'jobs', 'n%02d.tsv' % j); op = os.path.join(TR, 'out', 'n%02d.tsv' % j)
        if not (os.path.exists(jp) and os.path.exists(op)):
            continue
        src = {l.split(chr(9))[0]: l.split(chr(9))[1] for l in open(jp, encoding='utf-8') if chr(9) in l}
        for l in open(op, encoding='utf-8'):
            q = l.rstrip(chr(10)).split(chr(9))
            if len(q) >= 3 and q[0] in src:
                nmt[src[q[0]]] = (q[1].strip(), q[2].strip())
    xp = os.path.join(TR, 'out', 'n_extra.tsv')  # 안내역·비서 표 등 추가 인명(직접 번역)
    if os.path.exists(xp):
        for l in open(xp, encoding='utf-8'):
            q = l.rstrip(chr(10)).split(chr(9))
            if len(q) >= 3:
                nmt.setdefault(q[0], (q[1].strip(), q[2].strip()))
    name_edits = []  # (파일, 오프셋, 원래 바이트길이, 한국어)
    KJ = re.compile('[一-鿿]')
    keep = set()
    COMPACT = ()
    # 비서·안내역 표: 칸 6바이트(3음절). 일본어 발음이 안 맞는 칸은 비워 라벨이 맞는 쪽만 보이게(예: 如月英里子 → 에리코)
    LABEL6 = ('053', '054', '068', '069')
    hira1 = set(json.load(open(ko.CHARMAP, encoding='utf-8'))['hira']) if os.path.exists(ko.CHARMAP) else set()
    def blen(cand, f=None):
        if f in COMPACT:
            return sum(1 if c in hira1 else 2 for c in cand)
        return len(cand.encode('cp949', 'replace'))
    def okc(cand, cap, f=None):
        return cand and all('가' <= c <= '힣' or c in 'ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ' for c in cand) and blen(cand, f) <= cap
    for f in names.FILES:
        sc = names.scan(f)
        # 같은 레코드의 성·이름(오프셋 차 8 이하로 이웃한 칸): 둘 다 일본어 발음이 맞을 때만 일본어 발음, 아니면 둘 다 한자음
        use = {}
        i = 0
        while i < len(sc):
            grp = [sc[i]]
            while i + 1 < len(sc) and sc[i + 1][0] - sc[i][0] <= 8 and len(grp) < 2:
                i += 1; grp.append(sc[i])
            jp_ok = all(s in nmt and okc(nmt[s][0], cap, f) for off, s, cap in grp)
            any_jp = any(s in nmt and okc(nmt[s][0], cap, f) for off, s, cap in grp)
            for off, s, cap in grp:
                if f in LABEL6 and not jp_ok and any_jp:
                    use[off] = 0 if (s in nmt and okc(nmt[s][0], cap, f)) else 'empty'
                else:
                    use[off] = 0 if jp_ok else 1
            i += 1
        for off, s, cap in sc:
            k = None
            if use[off] == 'empty' and not os.environ.get('NONAMES'):
                name_edits.append((f, off, len(s.encode('cp932')), '', s)); continue
            if s in nmt and not os.environ.get('NONAMES'):
                for idx in (use[off], 1 - use[off]):
                    if okc(nmt[s][idx], cap, f):
                        k = nmt[s][idx]; break
            if k is None:
                keep |= set(KJ.findall(s))
            else:
                name_edits.append((f, off, len(s.encode('cp932')), k, s))
                allc.update({c: 0 for c in k if '가' <= c <= '힣'})
    lv1 = {bytes([c >> 8, c & 255]).decode('cp932') for c in ko.KANJI_CODES}
    keep = (keep & lv1) | set(horsepatch.KEEP_KANJI) | {'万', '億'}  # 금액 단위: 코드가 직접 씀 → 글리프만 만/억
    # 말 이름 낱말 사전(003)
    wt = {}
    for j in range(5):
        jp = os.path.join(TR, 'jobs', 'w%02d.tsv' % j); op = os.path.join(TR, 'out', 'w%02d.tsv' % j)
        if not (os.path.exists(jp) and os.path.exists(op)) or os.environ.get('NOWORDS'):
            continue
        for l in open(op, encoding='utf-8'):
            q = l.rstrip(chr(10)).split(chr(9))
            if len(q) >= 2 and q[1].strip() and q[0].startswith('w'):
                wt[int(q[0][1:])] = q[1].strip().replace(' ', '')
    # 말 이름
    hn = HashDict()
    a = [l.rstrip(chr(10)).split(chr(9)) for l in open(os.path.join(TR, 'jobs/h00.tsv'), encoding='utf-8')]
    ho = load_tsv('h00')
    for x in a:
        if x[0] in ho:
            hn[x[1]] = ho[x[0]].strip()
    sp = os.path.join(TR, 'out', 'h00_short.json')
    if os.path.exists(sp):
        short = json.load(open(sp, encoding='utf-8'))
        byh = {jpkey(x): x for x in hn}
        for kk, vv in short.items():
            hn[byh.get(kk, kk)] = vv  # 해시 키면 원문 키로 되돌려 덮어씀
    hfreq = horsepatch.name_syllables(list(hn.values()) + list(wt.values()))
    for c in hfreq:
        allc[c] += 0
    # 히라가나 칸(1바이트)은 MSG 빈도 기준 상위 55, 나머지는 한자 칸(말 이름 음절은 앞쪽 행 우선)
    freq = {c: msgc.get(c, 0) * 1000 + other.get(c, 0) + hfreq.get(c, 0) for c in allc}
    cm = ko.make_charmap(freq, keep_kanji=keep, first=list(hfreq))
    ko.set_charmap(cm)
    json.dump(cm, open(ko.CHARMAP, 'w', encoding='utf-8'), ensure_ascii=False)
    log('한글 음절 %d (MSG %d), 보존 한자 %d' % (len(allc), len(msgc), len(keep)))

    elf = open(os.path.join(R, 'work/orig/SLPM_669.50'), 'rb').read()
    md = open(os.path.join(R, 'work/orig/WP7MSG.DAT'), 'rb').read()
    tmsg = t['msg']
    if os.environ.get('NOTR'):  # 시험용: 지정한 줄 id 접두어(블록 등)는 번역하지 않음
        pre = tuple(os.environ['NOTR'].split(','))
        tmsg = {k: v for k, v in tmsg.items() if not k.startswith(pre)}
    newmsg, elf2, sizes = build_msg.rebuild(elf, md, tmsg)
    log('MSG %d → %d, 블록 최대 %d, 블록0 %d' % (len(md), len(newmsg), max(sizes), sizes[0]))
    elf3, bad = build_elf.apply(elf2, {} if os.environ.get('NOELF') else t['elf'], log)
    elf3 = keyboard(elf3)
    # 말 이름: 해독 함수 확장 + DB 이름 칸
    henc = horsepatch.Encoder(cm, hfreq)
    code = horsepatch.assemble(henc.t1_codes())
    e3 = bytearray(elf3)
    o = horsepatch.START - 0x100000 + 0x80
    if not os.environ.get('NOHORSE'):
        e3[o:o + len(code)] = code
        ce = horsepatch.assemble_enc()
        oe = horsepatch.ENC_START - 0x100000 + 0x80
        e3[oe:oe + len(ce)] = ce
        import struct as _st
        _st.pack_into('<I', e3, 0x1EF140 - 0x100000 + 0x80, (2 << 26) | (horsepatch.ENC_TRAMP >> 2))  # move s1,a0 → j TRAMP
    elf3 = bytes(e3)
    hsub = {}
    nfit = nskip = 0
    miss8 = []
    p8 = os.path.join(TR, 'out', 'h_short8.json')  # 8바이트 칸용 줄인 이름
    hn8 = json.load(open(p8, encoding='utf-8')) if os.path.exists(p8) else {}
    for f, rs, off in horses.TABLES:
        hsub[f] = bytearray(open(os.path.join(R, 'work/data/%s.bin' % f), 'rb').read())
    for f, o2, nm in ([] if os.environ.get('NOHORSE') else horses.scan()):
        lim = 9
        k = (hn8.get(nm) if lim == 8 else None) or hn.get(nm)
        enc = henc.fit(k, lim) if k else None
        if enc is None:
            nskip += 1; miss8.append(nm) if lim == 8 else None; continue
        hsub[f][o2:o2 + len(enc) + 1] = enc + bytes(1)
        nfit += 1
    log('말 이름 %d 기록, %d 유지(길이 초과/미번역)' % (nfit, nskip))
    if miss8:
        log('8바이트 칸 초과: ' + ' '.join('%s=%s' % (m, hn.get(m)) for m in miss8))
    # 낱말 사전
    d003 = open(os.path.join(R, 'work/data/003.bin'), 'rb').read()
    n_w, items = words.parse(d003)
    neww = {}
    wbad = 0
    for k, kname in wt.items():
        old = items[2 * k]
        j = 0
        while j < len(old) and (1 <= old[j] <= 0x56 or old[j] == 0xFE):
            j += 1
        try:
            neww[k] = henc.encode(kname) + old[j:]
        except Exception:
            wbad += 1
    n003 = words.build(d003, neww)
    over = len(n003) - len(d003)
    if over > 0:
        grow = sorted(((len(v) - len(items[2 * k]), k) for k, v in neww.items()), reverse=True)
        for g, k in grow:
            if over <= 0 or g <= 0:
                break
            del neww[k]; over -= g; wbad += 1
        n003 = words.build(d003, neww)
    if len(n003) > len(d003):
        raise ValueError('003 크기 초과 %d > %d' % (len(n003), len(d003)))
    hsub['003'] = bytearray(n003 + bytes(max(0, len(d003) - len(n003))))
    log('낱말 %d 한글화 (실패 %d), 003 %d → %d' % (len(neww), wbad, len(d003), len(n003)))
    # 인명 표
    for f, off, ol, k, s0 in name_edits:
        if f not in hsub:
            hsub[f] = bytearray(open(os.path.join(R, 'work/data/%s.bin' % f), 'rb').read())
        enc = ko.encode(k, f in COMPACT)
        if len(enc) > max(ol, 6 if f in COMPACT else 8):
            raise ValueError('인명 칸 초과 %s %x %s' % (f, off, k))
        hsub[f][off:off + max(ol, len(enc)) + 1] = enc + bytes(max(ol, len(enc)) + 1 - len(enc))
    log('인명 %d 칸 한글화' % len(name_edits))
    log('ELF 문자열 적용 (길이 초과 %d)' % bad)

    idx = wp7data.index(elf)
    sub = {}
    sub[1] = fontgen.build(open(os.path.join(R, 'work/data/001.bin'), 'rb').read(), cm)
    d071 = open(os.path.join(R, 'work/data/071.bin'), 'rb').read()
    sub[71] = build_race(d071, t['race'])
    d074 = open(os.path.join(R, 'work/data/074.bin'), 'rb').read()
    sub[74] = build_course(d074, t['course'])
    for f, b in hsub.items():
        sub[int(f)] = bytes(b)
    d170 = open(os.path.join(R, 'work/data/170.bin'), 'rb').read()
    sub[170] = build_comm(d170, t['comm'])
    log('170 %d → %d' % (len(d170), len(sub[170])))
    import gfx
    if not os.environ.get('NOGFX'):
        gfx.apply_all()
    extra = os.path.join(R, 'work/gfx_patched')
    if os.path.isdir(extra) and not os.environ.get('NOGFX'):
        for f in os.listdir(extra):
            if re.fullmatch(r'\d{3}\.bin', f) and f[:3] not in os.environ.get('GFXSKIP', '').split(','):
                sub[int(f[:3])] = open(os.path.join(extra, f), 'rb').read()
    if os.environ.get('ONLYSUB'):  # 시험용: 지정한 서브파일만 바꿈
        keep_s = {int(x) for x in os.environ['ONLYSUB'].split(',')}
        for k in list(sub):
            if k not in keep_s:
                sub.pop(k)
    for k in [int(x) for x in os.environ.get('SKIPSUB', '').split(',') if x]:
        sub.pop(k, None)
    log('서브파일 %d' % len(sub))

    iso.patch(SRC_ISO, out_iso, {'/WP7MSG.DAT': newmsg, '/SLPM_669.50': elf3}, log)
    with open(out_iso, 'r+b') as f:
        ents = iso.walk(f)
        base = ents['/WP7DATA.DAT']['lba']
        starts = sorted(a for a, b in idx)
        for i, data in sub.items():
            a, size = idx[i]
            nxt = min([s for s in starts if s > a] + [a + 1 << 30])
            if len(data) > (nxt - a) * 2048 or len(data) > size + ((-size) % 2048):
                raise ValueError('서브파일 %d 크기 초과 %d > %d' % (i, len(data), size))
            f.seek((base + a) * 2048)
            f.write(data)
    log('완료', out_iso)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else OUT_ISO)
