# -*- coding: utf-8 -*-
"""170 실황 중계 → translation/jobs/cNN.tsv. 코드는 {0E} {0F} {02} 처럼 16진 이름으로."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comm, jobs
R = jobs.R
d = open(os.path.join(R, 'work/data/170.bin'), 'rb').read()
top, sub, starts, U = comm.parse(d)
uniq = {}
for s in starts:
    for ln in comm.unit_lines(U[s]):
        if ln[0][0] == 's':
            continue
        txt = ''.join(v.decode('cp932') if k == 't' else '{%02X}' % v[1] for k, v in ln)
        if re.search(r'[぀-ヿ一-鿿]', txt) and txt not in uniq:
            uniq[txt] = 'c%04d' % len(uniq)
json.dump(uniq, open(os.path.join(R, 'work/trans/comm_uniq.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
items = [(k, s, '') for s, k in uniq.items()]
for j, part in enumerate(jobs.split(items, 18000)):
    jobs.write('c%02d' % j, part)
print(len(items))
