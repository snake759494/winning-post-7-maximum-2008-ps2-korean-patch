# -*- coding: utf-8 -*-
"""시험 빌드: 모든 MSG 줄을 가짜 한국어로 바꾸고 글꼴을 넣어 work/test.iso 생성"""
import json, os, re, sys, struct, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ko, fontgen, build_msg, iso, wp7data
R = ko.ROOT
SAMPLE = ('경마는 혈통의 스포츠입니다 오늘도 좋은 하루 되세요 조교사와 기수가 함께 말을 키워 '
          '목장에서 태어난 망아지가 언젠가 큰 경주에서 우승하기를 바랍니다 ')
src = json.load(open(os.path.join(R, 'work/trans/msg_src.json'), encoding='utf-8'))
PH = re.compile(r'(\{\d+\}|\n)')
tr = {}
k = 0
for x in src:
    parts = PH.split(x['src'])
    o = []
    for p in parts:
        if PH.fullmatch(p) or p == '':
            o.append(p); continue
        n = max(1, int(len(p) * 0.85))
        o.append(''.join(SAMPLE[(k + i) % len(SAMPLE)] for i in range(n))); k += n
    tr[x['id']] = ''.join(o)
freq = collections.Counter(c for v in tr.values() for c in v if '가' <= c <= '힣')
cm = ko.make_charmap(freq)
ko.set_charmap(cm)
json.dump(cm, open(os.path.join(R, 'work/charmap.json'), 'w', encoding='utf-8'), ensure_ascii=False)
elf = open(os.path.join(R, 'work/orig/SLPM_669.50'), 'rb').read()
md = open(os.path.join(R, 'work/orig/WP7MSG.DAT'), 'rb').read()
newmsg, newelf, sizes = build_msg.rebuild(elf, md, tr)
print('블록 크기 최대', max(sizes), '블록0', sizes[0], 'MSG', len(md), '->', len(newmsg))
fnt = fontgen.build(open(os.path.join(R, 'work/data/001.bin'), 'rb').read(), cm)
idx = wp7data.index(elf)
src_iso = os.path.join(R, 'Winning Post 7 Maximum 2008 (Japan).iso')
dst = os.path.join(R, 'work/test.iso')
iso.patch(src_iso, dst, {'/WP7MSG.DAT': newmsg, '/SLPM_669.50': newelf})
with open(dst, 'r+b') as f:
    ents = iso.walk(f)
    base = ents['/WP7DATA.DAT']['lba']
    f.seek(base * 2048 + idx[1][0] * 2048); f.write(fnt)
print('ok', dst)
