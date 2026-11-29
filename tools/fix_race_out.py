# -*- coding: utf-8 -*-
"""잘린 경주명 용어(표 약칭)로 번역된 기존 출력을 온전한 이름으로 교정. 사용: python tools/fix_race_out.py m00 m01 ..."""
import os, sys
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
T = chr(9); N = chr(10)
bad = [l.rstrip(N).split(T) for l in open(os.path.join(R, 'work/trans/race_bad.tsv'), encoding='utf-8')]
jj = [l.rstrip(N).split(T) for l in open(os.path.join(R, 'translation/jobs/g_racefull.tsv'), encoding='utf-8')]
oo = [l.rstrip(N).split(T) for l in open(os.path.join(R, 'translation/out/g_racefull.tsv'), encoding='utf-8')]
full = {x[1]: y[1] for x, y in zip(jj, oo)}
pairs = sorted([(jp, k, full[jp]) for _, jp, k in bad if jp in full and k != full[jp]], key=lambda t: -len(t[1]))
EXTRA = [('BC 턴프', 'BC 터프')]
fixed = 0
for name in sys.argv[1:]:
    src = {}
    for l in open(os.path.join(R, 'translation/jobs/%s.tsv' % name), encoding='utf-8'):
        p = l.rstrip(N).split(T)
        if len(p) >= 2:
            src[p[0]] = p[1]
    outp = os.path.join(R, 'translation/out/%s.tsv' % name)
    if not os.path.exists(outp):
        continue
    lines = open(outp, encoding='utf-8').read().split(N)
    for i, l in enumerate(lines):
        if T not in l:
            continue
        k, v = l.split(T, 1)
        s = src.get(k, '')
        for jp, bk, fk in pairs:
            if jp in s and bk in v and fk not in v:
                v = v.replace(bk, fk); fixed += 1
        for a, b in EXTRA:
            if a in v:
                v = v.replace(a, b); fixed += 1
        lines[i] = k + T + v
    open(outp, 'w', encoding='utf-8', newline=N).write(N.join(lines))
print('fixed', fixed)
