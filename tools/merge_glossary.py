# -*- coding: utf-8 -*-
"""용어집 합치기: 가타카나(H,P 분류) + 경주명 → translation/glossary.tsv"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jobs
R = jobs.R


def load(job, out):
    a = [l.rstrip('\n').split('\t') for l in open(os.path.join(R, job), encoding='utf-8')]
    b = [l.rstrip('\n').split('\t') for l in open(os.path.join(R, out), encoding='utf-8')]
    return a, b


g = {}
for n in ('g_kata1', 'g_kata2'):
    a, b = load('translation/jobs/%s.tsv' % n, 'translation/out/%s.tsv' % n)
    for x, y in zip(a, b):
        if len(y) >= 3 and y[2] in ('H', 'P') and y[1].strip():
            g[x[1]] = y[1]
a, b = load('translation/jobs/g_race.tsv', 'translation/out/g_race.tsv')
race = {}
for x, y in zip(a, b):
    if len(y) >= 2 and y[1].strip():
        race[x[1]] = y[1]
full = {}
fp = os.path.join(R, 'translation/out/g_racefull.tsv')
if os.path.exists(fp):
    jj = [l.rstrip(chr(10)).split(chr(9)) for l in open(os.path.join(R, 'translation/jobs/g_racefull.tsv'), encoding='utf-8')]
    oo = [l.rstrip(chr(10)).split(chr(9)) for l in open(fp, encoding='utf-8')]
    for x, y in zip(jj, oo):
        full[x[1]] = y[1]
race.update(full)
# 경주명은 긴 이름(보통 짝의 첫째)만 용어로 — 짧은 약칭은 표 전용
for jp, ko in race.items():
    if len(jp) >= 3 and not jp.endswith('Ｓ') and not jp.endswith('Ｃ') and not jp.endswith('Ｈ'):
        g.setdefault(jp, ko)
with open(os.path.join(R, 'translation/glossary.tsv'), 'w', encoding='utf-8', newline='\n') as f:
    for k in sorted(g, key=lambda s: (-len(s), s)):
        f.write('%s\t%s\n' % (k, g[k]))
print('glossary', len(g))
