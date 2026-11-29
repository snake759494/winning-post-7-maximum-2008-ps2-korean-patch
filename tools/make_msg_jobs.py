# -*- coding: utf-8 -*-
"""MSG 번역 작업 파일 생성.
work/trans/msg_src.json → 고유 원문 목록(work/trans/msg_uniq.json) → translation/jobs/mNN.tsv (+ mNN_glossary.tsv)
용어집: translation/glossary.tsv (일본어<TAB>한국어) 가 있으면 작업마다 등장 항목만 뽑아 붙인다."""
import json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msg, units

R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
CHARS_PER_JOB = 17000


def callee_text(B, mid):
    b, i = divmod(mid, 1000)
    if b >= len(B) or i >= len(B[b]):
        return '?'
    try:
        els = units.entry_lines(B[b][i])
    except msg.ParseError:
        return '?'
    out = []
    mode = 'H'
    for k, v in els:
        if k == 'L':
            s, codes, mode = units.line_to_str(v, mode)
            out.append(re.sub(r'\{\d+\}', '○', s))
    t = ' / '.join(x for x in out if x.strip())
    t = t.replace(chr(10), ' ').replace(chr(9), ' ')
    return t[:40] if t else '?'


def main():
    e = open(os.path.join(R, 'work/orig/SLPM_669.50'), 'rb').read()
    d = open(os.path.join(R, 'work/orig/WP7MSG.DAT'), 'rb').read()
    B = msg.blocks(e, d)
    src = json.load(open(os.path.join(R, 'work/trans/msg_src.json'), encoding='utf-8'))
    uniq = {}
    order = []
    for x in src:
        k = x['src']
        if k not in uniq:
            hints = []
            for n, h in enumerate(x['codes']):
                c = bytes.fromhex(h)
                if c[:2] == b'\x01\x43' or c[:2] == b'\x01\x4a':
                    mid = struct.unpack_from('<H', c, 2)[0]
                    hints.append('{%d}=「%s」' % (n, callee_text(B, mid)))
            uniq[k] = {'key': 'm%05d' % len(order), 'src': k, 'hint': ' '.join(hints), 'ids': []}
            order.append(k)
        uniq[k]['ids'].append(x['id'])
    json.dump([uniq[k] for k in order], open(os.path.join(R, 'work/trans/msg_uniq.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    gl = []
    gp = os.path.join(R, 'translation/glossary.tsv')
    if os.path.exists(gp):
        for l in open(gp, encoding='utf-8'):
            p = l.rstrip('\n').split('\t')
            if len(p) >= 2 and p[0]:
                gl.append((p[0], p[1]))
        gl.sort(key=lambda x: -len(x[0]))
    jobs = []
    cur = []
    n = 0
    for k in order:
        cur.append(uniq[k]); n += len(k)
        if n >= CHARS_PER_JOB:
            jobs.append(cur); cur = []; n = 0
    if cur:
        jobs.append(cur)
    jd = os.path.join(R, 'translation/jobs')
    for j, items in enumerate(jobs):
        name = 'm%02d' % j
        with open(os.path.join(jd, name + '.tsv'), 'w', encoding='utf-8', newline='\n') as f:
            for it in items:
                s = it['src'].replace('\t', ' ').replace('\n', '\\n')
                f.write('%s\t%s%s\n' % (it['key'], s, ('\t' + it['hint']) if it['hint'] else ''))
        if gl:
            text = ''.join(it['src'] for it in items)
            used = [(a, b) for a, b in gl if a in text]
            with open(os.path.join(jd, name + '_glossary.tsv'), 'w', encoding='utf-8', newline='\n') as f:
                for a, b in used:
                    f.write('%s\t%s\n' % (a, b))
    print('unique', len(order), 'jobs', len(jobs))


if __name__ == '__main__':
    main()
