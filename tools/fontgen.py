# -*- coding: utf-8 -*-
"""한글 글리프 생성: 원본 글꼴(WP7DATA 001, 24x24 4bpp)에 charmap 대로 한글을 그려 넣는다.
글꼴: NanumSquareNeo-cBd (원본의 굵은 고딕과 가장 가까움)."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ko

TTF = os.path.join(ko.ROOT, 'NanumSquareNeo-cBd.ttf')
SIZE = 23
GB = 288


def render(ch, f):
    im = Image.new('L', (24 * 4, 24 * 4), 0)
    dr = ImageDraw.Draw(im)
    fb = ImageFont.truetype(TTF, SIZE * 4)
    bb = dr.textbbox((0, 0), '한', font=fb)  # 기준 상자(높이 기준을 글자마다 고정)
    w = dr.textbbox((0, 0), ch, font=fb)
    x = (96 - (w[2] - w[0])) // 2 - w[0]
    y = (96 - (bb[3] - bb[1])) // 2 - bb[1]
    dr.text((x, y), ch, font=fb, fill=255)
    a = np.asarray(im.resize((24, 24), Image.LANCZOS), np.float32)
    a = np.clip(a * 1.15, 0, 255)
    return np.clip(np.round(a / 17), 0, 15).astype(np.uint8)


def pack(g):
    g = g.reshape(-1)
    return bytes((g[0::2] | (g[1::2] << 4)).astype(np.uint8))


def build(src, cm=None):
    cm = cm or ko.charmap()
    b = bytearray(src)
    f = None
    for ch, byte in cm['hira'].items():
        i = ko.glyph_index(ko.HIRA_CODE[byte])
        b[i * GB:(i + 1) * GB] = pack(render(ch, f))
    for ch, code in cm['kanji'].items():
        i = ko.glyph_index(code)
        b[i * GB:(i + 1) * GB] = pack(render(ch, f))
    # 게임 코드가 직접 만드는 금액 단위(万·億)는 보존 한자 칸 → 글리프만 한글로
    used = set(cm['kanji'].values())
    for kj, ch in ALIAS.items():
        code = int.from_bytes(kj.encode('cp932'), 'big')
        if code not in used and 0x889F <= code <= 0x9872:
            i = ko.glyph_index(code)
            b[i * GB:(i + 1) * GB] = pack(render(ch, f))
    return bytes(b)


ALIAS = {'万': '만', '億': '억'}
