# -*- coding: utf-8 -*-
"""ELF 일본어 문자열 추출: 데이터 구간에서 NUL 로 끝나는 CP932 문자열 중
코드(lui+addiu/ori/lw…) 또는 데이터 포인터로 시작 주소가 참조되는 것.
cap = 시작부터 다음 비영 바이트 직전까지(NUL 하나는 남김)."""
import json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mips

LO, HI = 0x400000, 0x483800
JPRE = re.compile(r'[぀-ヿ一-鿿ｦ-ﾟ]')


def code_refs(d):
    refs = {}
    end = mips.v2f(0x100000 + 0x330000)  # 코드 영역 대략(문자열 영역 앞)
    end = 0x400000
    W = struct.unpack_from('<%dI' % ((end - 0x80) // 4), d, 0x80)
    last = {}
    for i, w in enumerate(W):
        op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; imm = w & 0xFFFF
        if op == 0x0F:
            last[rt] = (imm << 16, i)
        elif op in (0x09, 0x0D, 0x23, 0x21, 0x25, 0x24, 0x20) and rs in last and i - last[rs][1] < 64:
            s = imm - 0x10000 if (imm & 0x8000 and op != 0x0D) else imm
            v = (last[rs][0] + s) & 0xFFFFFFFF
            refs.setdefault(v, []).append(mips.f2v(0x80 + 4 * i))
    return refs


def data_refs(d):
    refs = {}
    for o in range(0x380000, len(d) - 3, 4):
        v = struct.unpack_from('<I', d, o)[0]
        if 0x500000 <= v < 0x590000:
            refs.setdefault(v, []).append(o)
    return refs


def scan(d):
    pat = re.compile(rb'(?:[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc]|[\x20-\x7e\x0a]|[\xa1-\xdf])+\x00')
    cr = code_refs(d)
    dr = data_refs(d)
    out = []
    for m in pat.finditer(d, LO, HI):
        s0 = m.start()
        raw = m.group()[:-1]
        # 참조되는 시작점을 찾는다(문자열 중간에서 시작하는 참조도 있음)
        for k in range(len(raw)):
            va = mips.f2v(s0 + k)
            if va in cr or va in dr:
                break
        else:
            continue
        if k:
            # 앞부분은 다른 데이터일 수 있다 — 참조 시작점부터
            raw = raw[k:]
            s0 += k
        try:
            u = raw.decode('cp932')
        except UnicodeDecodeError:
            continue
        if not JPRE.search(u):
            continue
        e = s0 + len(raw)
        j = e
        while j < len(d) and d[j] == 0:
            j += 1
        cap = j - s0 - 1
        va = mips.f2v(s0)
        out.append(dict(off=s0, va=va, src=u, len=len(raw), cap=cap,
                        ncode=len(cr.get(va, [])), ndata=len(dr.get(va, []))))
    return out


if __name__ == '__main__':
    d = mips.data()
    r = scan(d)
    R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    json.dump(r, open(os.path.join(R, 'work/trans/elf_src.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(len(r), sum(len(x['src']) for x in r))
