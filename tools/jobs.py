# -*- coding: utf-8 -*-
"""공용: 작업 TSV 쓰기 + 용어집 주입"""
import os
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def glossary():
    gl = []
    gp = os.path.join(R, 'translation/glossary.tsv')
    if os.path.exists(gp):
        for l in open(gp, encoding='utf-8'):
            p = l.rstrip('\n').split('\t')
            if len(p) >= 2 and p[0]:
                gl.append((p[0], p[1]))
    gl.sort(key=lambda x: -len(x[0]))
    return gl


def write(name, items, gl=None):
    """items: [(key, src, hint)]"""
    jd = os.path.join(R, 'translation/jobs')
    with open(os.path.join(jd, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for k, s, h in items:
            s = s.replace(chr(9), ' ').replace(chr(10), chr(92) + 'n')
            h = (h or '').replace(chr(9), ' ').replace(chr(10), ' ')
            f.write('%s\t%s%s\n' % (k, s, ('\t' + h) if h else ''))
    gl = glossary() if gl is None else gl
    if gl:
        text = ''.join(s for k, s, h in items)
        used = [(a, b) for a, b in gl if a in text]
        with open(os.path.join(jd, name + '_glossary.tsv'), 'w', encoding='utf-8', newline='\n') as f:
            for a, b in used:
                f.write('%s\t%s\n' % (a, b))


def split(items, per=17000):
    out = []; cur = []; n = 0
    for it in items:
        cur.append(it); n += len(it[1])
        if n >= per:
            out.append(cur); cur = []; n = 0
    if cur:
        out.append(cur)
    return out
