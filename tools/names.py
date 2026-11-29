# -*- coding: utf-8 -*-
"""인명 표(WP7DATA 042~069)의 SJIS 이름 칸 추출/기록. 칸 크기 = 원래 길이 + 뒤따르는 0 개수 - 1 (최대 8)."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FILES = ['042', '043', '044', '045', '046', '048', '053', '054', '068', '057', '058', '059', '060', '061', '063', '069']
PAT = re.compile(rb'(?<![\x81-\x9f\xe0-\xfc])((?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){1,8})\x00')
KJ = re.compile('[一-鿿々ァ-ヶー]')
# 표별 레코드 크기와 이름 칸 위치(레코드 안 오프셋). 이 위치가 아닌 곳에서 잡힌 것은 데이터 바이트 → 버림
LAYOUT = {'042': (32, (4, 11)), '057': (32, (4, 11)), '043': (100, (30, 37, 57)), '058': (100, (30, 37, 57)),
          '044': (44, (16, 23)), '059': (44, (16, 23)), '045': (48, (16,)), '060': (48, (16,)),
          '046': (28, (2,)), '061': (28, (2,)), '048': (32, (4, 11)), '063': (32, (4, 11)),
          '053': (32, (4, 11)), '068': (32, (4, 11)), '054': (32, (4, 11)), '069': (32, (4, 11))}


def scan(f):
    d = open(os.path.join(R, 'work', 'data', f + '.bin'), 'rb').read()
    out = []
    for m in PAT.finditer(d):
        b = m.group(1)
        try:
            s = b.decode('cp932')
        except UnicodeDecodeError:
            continue
        if not KJ.search(s):
            continue
        st = m.start(1)
        if st >= 2 and 0x81 <= d[st - 2] <= 0xFC and 0x40 <= d[st - 1] <= 0xFC and not (0xA0 <= d[st - 2] <= 0xDF):
            try:
                d[st - 2:st].decode('cp932')
                continue  # 더 긴 이름의 중간에서 시작한 조각
            except UnicodeDecodeError:
                pass
        # 목장장 표(048/063): 이름 바로 앞 바이트가 0x80 표식. 앞 데이터 바이트와 붙어 가짜 한자(痼·園 등)가 되면 떼어 냄
        # 레코드 0x20바이트, 성 +4 / 이름 +0xB 고정 → 그 위치 앞에서 시작한 조각은 앞부분을 잘라 냄
        if f in ('048', '063') and st % 0x20 not in (4, 0xB):
            sh = (4 - st) % 0x20
            if sh > len(b) - 2 or sh % 2:
                continue
            b = b[sh:]; st += sh
            try:
                s = b.decode('cp932')
            except UnicodeDecodeError:
                continue
        if s[0] == '涅':
            b = b[2:]; s = s[1:]; st += 2
            if not s:
                continue
        lay = LAYOUT.get(f)
        if lay and st % lay[0] not in lay[1]:
            continue
        e = m.end(1); z = 0
        while e + z < len(d) and d[e + z] == 0 and z < 8:
            z += 1
        cap = max(min(len(b) + z - 1, 8), len(b))
        if f in ('053', '054', '068', '069'):
            cap = 6  # 성·이름 칸 7바이트(NUL 뒤 찌꺼기 바이트 있음)
        if cap < 4:
            continue
        out.append((st, s, cap))
    return out
