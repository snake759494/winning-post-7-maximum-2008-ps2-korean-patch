# -*- coding: utf-8 -*-
"""ELF 문자열 번역 적용(제자리, cap 이하). 키 e<오프셋>."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ko


def apply(elf, tr, log=print):
    """tr: {오프셋: 한국어}. 2바이트 인코딩(compact 아님)."""
    import json
    R = ko.ROOT
    src = {x['off']: x for x in json.load(open(os.path.join(R, 'work/trans/elf_src.json'), encoding='utf-8'))}
    b = bytearray(elf)
    bad = 0
    for o, t in tr.items():
        x = src[o]
        enc = ko.encode(t.replace('\n', '\n'), compact=False)
        if len(enc) > x['cap']:
            log('  ELF 길이 초과 %x %r (%d>%d)' % (o, t, len(enc), x['cap'])); bad += 1
            continue
        old = x['len']
        b[o:o + max(old, len(enc)) + 1] = enc + b'\0' * (max(old, len(enc)) + 1 - len(enc))
    return bytes(b), bad
