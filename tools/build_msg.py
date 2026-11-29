# -*- coding: utf-8 -*-
"""번역(줄 id → 한국어) 을 적용해 WP7MSG.DAT 와 ELF 블록 오프셋 표를 다시 만든다."""
import json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msg, units, ko

PH = re.compile(r'\{(\d+)\}')


def enc_line(ko_s, codes, compact=True):
    """번역 문자열({n} 자리표시 포함) → 바이트. 02-항 뒤에 텍스트가 붙으면 필드로 먹히지 않게 01 22 를 넣는다."""
    out = bytearray()
    pos = 0
    last_code = None
    for m in PH.finditer(ko_s):
        txt = ko_s[pos:m.start()]
        if txt:
            out += sep_if_needed(last_code, txt)
            out += enc_text(txt, compact)
        c = codes[int(m.group(1))]
        if c == bytes([0xA0, 0x00]):
            pos = m.end()
            continue  # 잘못 떼어진 한자 뒷바이트 자리 → 번역문에서는 없음
        out += c
        last_code = c
        pos = m.end()
    txt = ko_s[pos:]
    if txt:
        out += sep_if_needed(last_code, txt)
        out += enc_text(txt, compact)
    return bytes(out)


def sep_if_needed(code, txt):
    if code is None or code[0] != 0x02:
        return b''
    # 값 출력 코드 뒤 첫 바이트가 0x20 이상이면 필드/숫자로 먹힐 수 있음 → 항상 구분자
    return b'\x01\x22'


def enc_text(s, compact):
    s = s.replace('\r', '')
    out = bytearray()
    for ch in s:
        if ch == '\n':
            out.append(0x0A)
        elif ch in '\t\b':
            out.append(ord(ch))
        else:
            out += ko.enc_char(ch, compact)
    return bytes(out)


WRAP = 23        # 대화창 한 줄 칸 수(모든 글자·공백이 한 칸)
PH_W = 9         # 끼워 넣는 값(말 이름 등) 추정 폭 — 넉넉히 잡아 낱말 중간 끊김 방지


def wrap(ko_s, codes, col):
    """낱말 단위 줄바꿈: 칸을 넘길 낱말 앞 공백을 \\n 으로. 반환 (새 문자열, 끝 열)"""
    # 『…』 안 공백(예: 『WP6 2005』)에서는 끊지 않음
    ko_s = re.sub(r'『[^』\n]*』', lambda m: m.group(0).replace(' ', '\x00'), ko_s)
    res, col = _wrap(ko_s, codes, col)
    return res.replace('\x00', ' '), col


def _wrap(ko_s, codes, col):
    toks = re.split(r'(\{\d+\}|\n| )', ko_s)
    out = []
    last_space = None  # out 안 위치
    for t in toks:
        if t == '':
            continue
        if t == '\n':
            out.append(t); col = 0; last_space = None; continue
        if t == ' ':
            out.append(t); last_space = len(out) - 1; col += 1; continue
        if PH.fullmatch(t):
            c = codes[int(t[1:-1])]
            w = 0 if (c[:1] in (b'\x1b', b'\x1a') or c[:1] == bytes([0xA0])) else PH_W
        else:
            w = len(t)
        if col + w > WRAP and last_space is not None and col > 0:
            out[last_space] = '\n'
            # 공백 뒤 이미 붙은 토큰 폭 다시 계산
            col = sum(len(x) if not PH.fullmatch(x) else PH_W for x in out[last_space + 1:])
            last_space = None
        out.append(t); col += w
    return ''.join(out), col


# 원문 줄바꿈 없이 게임 자동 줄바꿈에 맡긴 대사(존댓말·구어체 끝맺음)도 낱말 줄바꿈 (설명문·뉴스 블록 제외)
SPEECH = re.compile('(です|ます|ません|ましょう|ください|でしょう|ね|よ|わ|な|か)[。！？…ー〜♪]*$|[！？。]')
NO_WRAP_BLOCKS = {0, 15} | set(range(23, 31)) | set(range(46, 59))


def speechlike(bi, s):
    return bi not in NO_WRAP_BLOCKS and bool(SPEECH.search(s))


def rebuild(elf, msgdat, tr, log=print, do_wrap=True):
    """tr: {줄id: 번역}. 반환 (새 MSG bytes, 새 ELF bytes, 블록 크기 목록)"""
    B = msg.blocks(elf, msgdat)
    offs = list(struct.unpack_from('<%dI' % (msg.NBLK + 1), elf, msg.TAB))
    newb = []
    for bi, ents in enumerate(B):
        ne = []
        for ei, en in enumerate(ents):
            try:
                els = units.entry_lines(en)
            except msg.ParseError:
                ne.append(en); continue
            mode = 'H'; li = 0; col = 0
            out = bytearray()
            # 원문에 줄바꿈이 있는 항목(여러 줄 창에 뜨는 대화문)만 낱말 줄바꿈
            multi = any(k == 'L' and any(p[0] == 't' and 0x0A in p[1] for p in v) for k, v in els)
            for kind, v in els:
                if kind == 'S':
                    out += v; continue
                s, codes, mode2 = units.line_to_str(v, mode)
                key = '%d.%d.%d' % (bi, ei, li)
                if key in tr and units.has_jp(s):
                    if mode != 'H':
                        out += b'\x1bH'
                    t = tr[key]
                    if do_wrap and (multi or speechlike(bi, s)):
                        t, col = wrap(t, codes, col)
                    out += enc_line(t, codes)
                    mode = 'H'
                else:
                    for k, x in v:
                        if k == 't': out += x
                        elif k == 'mode': out += b'\x1b' + x.encode()
                        elif x == bytes([0xA0, 0x00]): out += bytes([0xA0])
                        else: out += x
                    mode = mode2
                li += 1
            ne.append(bytes(out))
        newb.append(msg.build_block(ne))
    data = bytearray()
    noffs = []
    for b in newb:
        noffs.append(len(data)); data += b
    noffs.append(len(data))
    data += msgdat[offs[-1]:]  # 표 밖 꼬리 0x40 바이트 보존
    e2 = bytearray(elf)
    struct.pack_into('<%dI' % (msg.NBLK + 1), e2, msg.TAB, *noffs)
    sizes = [len(b) for b in newb]
    if sizes[0] > 0x29C0:
        raise ValueError('블록 0 크기 초과 %d > %d' % (sizes[0], 0x29C0))
    for i, z in enumerate(sizes):
        if z > 0x10000:
            raise ValueError('블록 %d 크기 초과 %d' % (i, z))
    return bytes(data), bytes(e2), sizes
