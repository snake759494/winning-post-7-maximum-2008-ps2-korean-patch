# -*- coding: utf-8 -*-
"""WP7MSG.DAT → work/trans/msg_src.json  (줄 단위 번역 원문)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msg, units
R = units.msg and os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
e = open(os.path.join(R, 'work/orig/SLPM_669.50'), 'rb').read()
d = open(os.path.join(R, 'work/orig/WP7MSG.DAT'), 'rb').read()
B = msg.blocks(e, d)
out = []
bad = []
for bi, ents in enumerate(B):
    for ei, en in enumerate(ents):
        try:
            els = units.entry_lines(en)
        except msg.ParseError:
            bad.append((bi, ei)); continue
        mode = 'H'; li = 0
        for kind, v in els:
            if kind == 'L':
                s, codes, mode2 = units.line_to_str(v, mode)
                if units.has_jp(s):
                    out.append({'id': '%d.%d.%d' % (bi, ei, li), 'src': s, 'codes': [c.hex() for c in codes]})
                mode = mode2; li += 1
os.makedirs(os.path.join(R, 'work/trans'), exist_ok=True)
json.dump(out, open(os.path.join(R, 'work/trans/msg_src.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
u = {}
for x in out: u.setdefault(x['src'], 0); u[x['src']] += 1
print('lines', len(out), 'unique', len(u), 'chars', sum(len(k) for k in u), 'bad', bad)
