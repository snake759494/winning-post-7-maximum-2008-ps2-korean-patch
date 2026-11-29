# -*- coding: utf-8 -*-
"""ELF 문자열 → translation/jobs/eNN.tsv (키 e<파일오프셋16진>, 힌트 '최대 N바이트')"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jobs
R = jobs.R
e = json.load(open(os.path.join(R, 'work/trans/elf_src.json'), encoding='utf-8'))
HW = re.compile(r'[｡-ﾟ]')
KANA1 = re.compile(r'^[ぁ-ゖァ-ヺー]$')
items = []
for x in e:
    s = x['src']; o = x['off']
    if o < 0x464000 or o >= 0x47C000:
        continue
    if HW.search(s) and not re.search(r'[぀-ヿ一-鿿]{2,}', s):
        continue
    if 0x469A18 <= o <= 0x469F68 and KANA1.match(s):
        continue  # 이름 입력 키보드
    items.append(('e%06x' % o, s, '최대 %d바이트' % x['cap']))
for j, part in enumerate(jobs.split(items, 9000)):
    jobs.write('e%02d' % j, part)
print(len(items))
