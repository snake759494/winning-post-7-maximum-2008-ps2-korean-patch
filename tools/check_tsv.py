# -*- coding: utf-8 -*-
"""번역 출력 TSV 검사: 키 순서, 일본어 잔존, KS X 1001 밖 한글, 자리표시·\n 개수, 바이트 제한."""
import re, sys, os
JP = re.compile('[぀-ヺヽ-ヿ一-鿿ｦ-ﾟ]')
PH = re.compile(r'\{\d+\}|%[-0-9]*[a-zA-Z]')
def ksx(ch):
    try: ch.encode('cp949'); return True
    except UnicodeEncodeError: return False
def load(p):
    return [l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8')
            if re.match(r'^[a-z]\w*\t', l)]
def check(job, out, col_src=1, col_dst=1):
    a = load(job); b = load(out); probs = []
    if [x[0] for x in a] != [y[0] for y in b]:
        probs.append(('KEYS', len(a), len(b)))
        bm = {y[0]: y for y in b}
    else:
        bm = None
    for x in a:
        y = bm.get(x[0]) if bm is not None else b[a.index(x)] if False else None
    pairs = zip(a, b) if bm is None else [(x, bm.get(x[0], [x[0], ''])) for x in a]
    for x, y in pairs:
        src = x[col_src]; dst = y[col_dst] if len(y) > col_dst else ''
        if not dst.strip(): probs.append((x[0], 'EMPTY')); continue
        if JP.search(dst): probs.append((x[0], 'JP', dst))
        bad = [c for c in dst if '가' <= c <= '힣' and not ksx(c)]
        if bad: probs.append((x[0], 'KSX', ''.join(bad)))
        if sorted(PH.findall(src)) != sorted(PH.findall(dst)): probs.append((x[0], 'PH', src, dst))
        if src.count('\n') != dst.count('\n'): probs.append((x[0], 'NL', src.count('\n'), dst.count('\n')))
        m = re.search(r'최대 (\d+)바이트', '\t'.join(x[2:]))
        if m:
            try: n = len(dst.encode('cp949'))
            except UnicodeEncodeError: n = 999
            if n > int(m.group(1)): probs.append((x[0], 'LEN', n, m.group(1), dst))
    return probs
if __name__ == '__main__':
    p = check(sys.argv[1], sys.argv[2])
    print(len(p), 'problems')
    for x in p[:60]: print(x)
