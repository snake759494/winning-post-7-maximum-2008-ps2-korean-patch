# -*- coding: utf-8 -*-
"""그래픽(텍스처) 글자 한글화.

1) detect  : python tools/gfx.py detect 098 0     → work/gfx/098_000.png(번호 붙인 확인용), translation/gfx/098_000.tsv(상자 목록)
2) 사람/에이전트가 tsv 의 각 상자에 일본어·한국어를 채움 (한국어 비우면 그 상자는 건드리지 않음)
3) apply   : python tools/gfx.py apply           → work/gfx_patched/NNN.bin (서브파일 통째), 미리보기 work/gfx/prev_*.png

tsv 칸: id  x  y  w  h  bg  jp  ko  [옵션]
  bg: T=투명 바탕(라벨 묶음) / F=단색 바탕(지우고 채움)
  옵션(쉼표): font=gothic|serif|pixel, size=N, align=l|c|r, color=RRGGBB, outline=RRGGBB|none, bold
"""
import os, sys, struct, re, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tex

R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DATA = os.path.join(R, 'work', 'data')
GDIR = os.path.join(R, 'translation', 'gfx')
WDIR = os.path.join(R, 'work', 'gfx')
FONTS = {
    'gothic': os.path.join(R, 'NanumSquareNeo-cBd.ttf'),
    'gothicb': os.path.join(R, 'NanumSquareNeo-dEb.ttf'),
    'serif': os.path.join(R, 'SeoulHangangM.ttf'),
    'serifb': os.path.join(R, 'SeoulHangangB.ttf'),
    'serifeb': os.path.join(R, 'SeoulHangangEB.ttf'),
    'pixel': os.path.join(R, 'work', 'fonts', 'Galmuri9.ttf'),
}


def load(fid):
    d = open(os.path.join(DATA, '%03d.bin' % fid), 'rb').read()
    return d, tex.entries(d)


# ------------------------------------------------------------------ 검출
def detect(fid, k, gap=5):
    from scipy import ndimage
    d, es = load(fid)
    e = es[k]
    rgba, ix, pal = tex.decode(d, e)
    a = rgba[..., 3] > 16
    opaque = a.mean() > 0.6
    if not opaque:
        m = a.copy(); kind = 'T'
    else:
        # 불투명 패널: 주변 중간값과 크게 다른 화소 = 글자 후보
        g = rgba[..., :3].astype(np.float32) @ np.array([0.3, 0.6, 0.1], np.float32)
        bgm = ndimage.median_filter(g, size=9)
        m = np.abs(g - bgm) > 40; kind = 'F'
    mm = ndimage.binary_dilation(m, structure=np.ones((3, 2 * gap + 1)))
    lab, n = ndimage.label(mm)
    boxes = []
    for sl in ndimage.find_objects(lab):
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        sub = m[y0:y1, x0:x1]
        if sub.sum() < 12:
            continue
        ys, xs = np.nonzero(sub)
        bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        if kind == 'F' and (bh > 40 or bw > 0.9 * e['w']):
            continue  # 패널 테두리 등 큰 덩어리 제외
        boxes.append((x0 + xs.min(), y0 + ys.min(), bw, bh, kind))
    boxes.sort(key=lambda b: (b[1] // 8, b[0]))
    os.makedirs(WDIR, exist_ok=True); os.makedirs(GDIR, exist_ok=True)
    name = '%03d_%03d' % (fid, k)
    annotate(rgba, boxes, os.path.join(WDIR, name + '.png'))
    p = os.path.join(GDIR, name + '.tsv')
    if not os.path.exists(p):
        with open(p, 'w', encoding='utf-8', newline=chr(10)) as fo:
            for i, (x, y, w, h, t) in enumerate(boxes):
                fo.write(chr(9).join([str(i), str(x), str(y), str(w), str(h), t, '', '', '']) + chr(10))
    return name, len(boxes), opaque


def annotate(rgba, boxes, path):
    """확인용 이미지: 확대 + 16px 눈금 + 상자 번호"""
    h, w = rgba.shape[:2]
    sc = 4 if max(w, h) <= 128 else (3 if max(w, h) <= 256 else 2)
    bg = Image.new('RGBA', (w, h), (30, 30, 70, 255))
    bg.alpha_composite(Image.fromarray(rgba, 'RGBA'))
    im = bg.convert('RGB').resize((w * sc, h * sc), Image.NEAREST)
    pad = 28
    can = Image.new('RGB', (w * sc + pad, h * sc + pad), (0, 0, 0))
    can.paste(im, (pad, pad))
    dr = ImageDraw.Draw(can)
    f = ImageFont.truetype(FONTS['gothic'], 11)
    for t in range(0, max(w, h) + 1, 16):
        if t <= w:
            dr.line([(pad + t * sc, pad - 6), (pad + t * sc, pad)], fill=(200, 200, 200))
            if t % 32 == 0: dr.text((pad + t * sc + 1, 2), str(t), fill=(200, 200, 200), font=f)
        if t <= h:
            dr.line([(pad - 6, pad + t * sc), (pad, pad + t * sc)], fill=(200, 200, 200))
            if t % 32 == 0: dr.text((1, pad + t * sc + 1), str(t), fill=(200, 200, 200), font=f)
    for i, b in enumerate(boxes):
        x, y, bw, bh = b[:4]
        dr.rectangle([pad + x * sc, pad + y * sc, pad + (x + bw) * sc - 1, pad + (y + bh) * sc - 1], outline=(255, 0, 0))
        dr.text((pad + x * sc + 1, pad + y * sc - 1), str(i), fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    can.save(path)


def crop(fid, k, x, y, w, h, path):
    """부분 확대(판독용)"""
    d, es = load(fid)
    rgba = tex.decode(d, es[k])[0]
    sub = rgba[max(0, y):y + h, max(0, x):x + w]
    bg = Image.new('RGBA', (sub.shape[1], sub.shape[0]), (30, 30, 70, 255))
    bg.alpha_composite(Image.fromarray(np.ascontiguousarray(sub), 'RGBA'))
    sc = max(1, min(8, 900 // max(sub.shape[:2])))
    bg.convert('RGB').resize((sub.shape[1] * sc, sub.shape[0] * sc), Image.NEAREST).save(path)


# ------------------------------------------------------------------ 렌더
def nearest(pal_rgba, c):
    p = pal_rgba[:, :3].astype(int)
    dd = ((p - np.array(c[:3])) ** 2).sum(1)
    return int(dd.argmin())


def style_of(rgba_box):
    """상자 안 화소로 글자색/테두리색 추정"""
    px = rgba_box.reshape(-1, 4)
    px = px[px[:, 3] > 100]
    if len(px) == 0:
        return (255, 255, 255), None
    lum = px[:, :3].astype(int) @ np.array([3, 6, 1])
    hi = px[lum >= np.percentile(lum, 70)]
    lo = px[lum <= np.percentile(lum, 20)]
    fg = tuple(int(v) for v in np.median(hi[:, :3], 0))
    ol = tuple(int(v) for v in np.median(lo[:, :3], 0))
    if sum(abs(a - b) for a, b in zip(fg, ol)) < 90:
        ol = None
    return fg, ol


PIXEL = [(8, 'Galmuri7.ttf', 8), (10, 'Galmuri9.ttf', 10), (13, 'Galmuri11.ttf', 12)]


def render_pixel(text, w, h, align='c', bold=False):
    """아주 작은 글자: 갈무리 비트맵 글꼴을 원래 크기로(안티앨리어싱 없이)."""
    for lim, fn, sz in PIXEL:
        if h <= lim or fn == PIXEL[-1][1]:
            break
    if bold and fn == 'Galmuri11.ttf':
        fn = 'Galmuri11-Bold.ttf'
    f = ImageFont.truetype(os.path.join(R, 'work', 'fonts', fn), sz)
    lines = text.split('\\n')
    tmp = Image.new('L', (1, 1)); dr = ImageDraw.Draw(tmp)
    bbs = [dr.textbbox((0, 0), ln or ' ', font=f) for ln in lines]
    tw = max(b[2] - b[0] for b in bbs); lh = sz + 1
    im = Image.new('L', (tw + 4, lh * len(lines) + 4), 0)
    dr = ImageDraw.Draw(im); dr.fontmode = '1'
    for i, (ln, b) in enumerate(zip(lines, bbs)):
        x = 2 + {'l': 0, 'c': (tw - (b[2] - b[0])) // 2, 'r': tw - (b[2] - b[0])}[align] - b[0]
        dr.text((x, 2 + i * lh), ln, font=f, fill=255)
    bb = im.getbbox()
    out = np.zeros((h, w), np.uint8)
    if not bb:
        return out
    im = im.crop(bb)
    iw, ih = im.size
    if iw > w or ih > h:
        im = im.resize((min(iw, w), min(ih, h)), Image.NEAREST)
        iw, ih = im.size
    ox = {'l': 0, 'c': (w - iw) // 2, 'r': w - iw}[align]
    oy = (h - ih) // 2
    out[oy:oy + ih, ox:ox + iw] = np.asarray(im)
    return out


def render_block(text, w, h, font, size, lh, align='l', indent=0):
    """문단: 고정 크기·줄 간격으로 단어 단위 자동 줄바꿈해 위에서부터 배치. '\\n' 은 강제 줄바꿈."""
    if font in ('auto', 'pixel') and size <= 12:
        fp = os.path.join(R, 'work', 'fonts', 'Galmuri11.ttf' if size > 10 else 'Galmuri9.ttf'); S = 1
    else:
        fp = FONTS.get('gothic' if font == 'auto' else font, FONTS['gothic']); S = 4
    f = ImageFont.truetype(fp, size * S)
    tmp = Image.new('L', (1, 1)); dr = ImageDraw.Draw(tmp)
    lines = []
    for para in text.split('\\n'):
        words = para.split(' ')
        cur = ' ' * indent if indent else ''
        for wd in words:
            t = (cur + ' ' + wd) if cur.strip() else (cur + wd)
            if dr.textlength(t, font=f) / S <= w or not cur.strip():
                cur = t
            else:
                lines.append(cur); cur = wd
        lines.append(cur)
    im = Image.new('L', (w * S, max(h, lh * len(lines)) * S), 0)
    d2 = ImageDraw.Draw(im)
    if S == 1:
        d2.fontmode = '1'
    for i, ln in enumerate(lines):
        tl = d2.textlength(ln, font=f)
        x = {'l': 0, 'c': (w * S - tl) / 2, 'r': w * S - tl}[align]
        d2.text((x, i * lh * S), ln, font=f, fill=255)
    if S > 1:
        im = im.resize((w, im.size[1] // S), Image.LANCZOS)
    a = np.asarray(im)[:h]
    out = np.zeros((h, w), np.uint8); out[:a.shape[0]] = a
    return out


def render_text(text, w, h, font='gothic', size=None, align='c', bold=False):
    """흰 글자 마스크(0~255)를 w×h 에 맞춰 만든다(가로가 넘치면 가로로 압축)."""
    if font == 'pixel' or (font == 'auto' and h <= 12):
        return render_pixel(text, w, h, align, bold)
    if font == 'auto':
        font = 'gothic'
    fp = FONTS.get(font, FONTS['gothic'])
    S = 4
    size = size or max(8, h - 2)
    f = ImageFont.truetype(fp, size * S)
    lines = text.split('\\n')
    tmp = Image.new('L', (1, 1)); dr = ImageDraw.Draw(tmp)
    bbs = [dr.textbbox((0, 0), ln or ' ', font=f) for ln in lines]
    tw = max(b[2] - b[0] for b in bbs)
    asc, desc = f.getmetrics()
    lh = asc + desc
    th = lh * len(lines)
    im = Image.new('L', (tw + 8 * S, th + 4 * S), 0)
    dr = ImageDraw.Draw(im)
    for i, (ln, b) in enumerate(zip(lines, bbs)):
        x = 4 * S + ({'l': 0, 'c': (tw - (b[2] - b[0])) // 2, 'r': tw - (b[2] - b[0])}[align]) - b[0]
        dr.text((x, 2 * S + i * lh), ln, font=f, fill=255, stroke_width=(S if bold else 0), stroke_fill=255)
    bb = im.getbbox()
    if not bb:
        return np.zeros((h, w), np.uint8)
    im = im.crop(bb)
    iw, ih = im.size
    tw_t = iw / S; th_t = ih / S
    scale = min(1.0, (h) / th_t)
    nh = max(1, round(th_t * scale)); nw = max(1, round(tw_t * scale))
    if nw > w:
        nw = w  # 가로 압축
    im = im.resize((nw, nh), Image.LANCZOS)
    out = np.zeros((h, w), np.uint8)
    ox = {'l': 0, 'c': (w - nw) // 2, 'r': w - nw}[align]
    oy = (h - nh) // 2
    out[oy:oy + nh, ox:ox + nw] = np.asarray(im)
    return out


def measure_ink(rgba, x, y, w, h, fg, bg, e):
    """원본 글자 획(테두리 제외)의 실제 범위 (x0,y0,x1,y1) — 상자 좌표. 못 찾으면 None"""
    sub = rgba[y:y + h, x:x + w].astype(int)
    if sub.size == 0:
        return None
    if bg == 'T':
        d = np.sqrt(((sub[..., :3] - np.array(fg)) ** 2).sum(-1))
        m = (sub[..., 3] > 120) & (d < 90)
    else:
        ring = np.concatenate([rgba[max(0, y - 1), x:x + w], rgba[min(e['h'] - 1, y + h), x:x + w],
                               rgba[y:y + h, max(0, x - 1)], rgba[y:y + h, min(e['w'] - 1, x + w)]]).astype(int)
        bgc = np.median(ring[:, :3], 0)
        m = np.sqrt(((sub[..., :3] - bgc) ** 2).sum(-1)) > 60
    if m.sum() < 8:
        return None
    # 드문 잡티 제외: 행·열 합이 아주 작은 가장자리는 버림
    # 세로: 가장 긴 연속 행 묶음(빈 행 1줄까지 허용) — 이웃 줄 글자 끝이 걸쳐도 제외
    r = m.sum(1) >= 1
    best = (0, 0, 0); s0 = None; gap = 0
    for i in range(len(r) + 1):
        on = i < len(r) and r[i]
        if on:
            if s0 is None: s0 = i
            last = i; gap = 0
        elif s0 is not None:
            gap += 1
            if gap > 1 or i == len(r):
                if last - s0 + 1 > best[0]: best = (last - s0 + 1, s0, last)
                s0 = None; gap = 0
    if best[0] == 0:
        return None
    y0, y1 = best[1], best[2] + 1
    cols = np.nonzero(m[y0:y1].sum(0) >= 1)[0]
    dens = float(m[y0:y1, cols[0]:cols[-1] + 1].mean())
    return (int(cols[0]), int(y0), int(cols[-1]) + 1, int(y1), dens)


MAXSQ = 0.66  # 가로 압축 한계(이보다 좁혀야 하면 전체 크기를 줄임)


def norm_heights(rgba, boxes, e):
    from collections import defaultdict
    grp = defaultdict(list)
    for b in boxes:
        o = b['opt']
        if 'wrap' in o or 'size' in o or 'nofit' in o or b['x'] < 0 or '\n' in b['ko']:
            continue
        sub = rgba[b['y']:b['y'] + b['h'], b['x']:b['x'] + b['w']].reshape(-1, 4).astype(int)
        vis = sub[sub[:, 3] > 180]
        fg = (255, 255, 255)
        if len(vis):
            sl = (vis[:, :3] @ np.array([3, 6, 1])) / 10
            fg = tuple(int(v) for v in np.median(vis[sl >= np.percentile(sl, 75)][:, :3], 0))
        if 'color' in o:
            c = o['color']; fg = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        ink = measure_ink(rgba, b['x'], b['y'], b['w'], b['h'], fg, b['bg'], e)
        if ink:
            grp[(b['h'], b['bg'])].append((b, ink))
    for lst in grp.values():
        hs = sorted(i[3] - i[1] for _, i in lst)
        tgt = hs[int(len(hs) * 0.8)] if len(hs) >= 3 else max(hs)
        dmed = float(np.median([i[4] for _, i in lst]))
        for b, (x0, y0, x1, y1, dn) in lst:
            cy = (y0 + y1) / 2
            ny0 = int(round(cy - tgt / 2)); ny0 = max(0, min(ny0, b['h'] - tgt))
            b['ink'] = (x0, ny0, x1, ny0 + tgt, dmed)


def fit_text(text, w, h, ink, pad, font, align, bold):
    """원본 글자 획 범위에 맞춰: 높이 = 원본 획 높이, 세로 위치 = 원본 획 위치, 가로는 상자 안(필요 시 압축)."""
    if font in ('auto', 'pixel'):
        font = 'gothic'
    S = 4
    ix0, iy0, ix1, iy1 = [v - pad for v in ink[:4]]
    if font == 'gothic' and len(ink) > 4 and ink[4] > 0.47:
        font = 'gothicb'  # 원본 획이 굵으면 굵은 글꼴
    fp = FONTS.get(font, FONTS['gothic'])
    ih = iy1 - iy0
    f = ImageFont.truetype(fp, max(8, ih) * S * 2)
    lines = text.split('\\n')
    tmp = Image.new('L', (1, 1)); dr = ImageDraw.Draw(tmp)
    bbs = [dr.textbbox((0, 0), ln or ' ', font=f) for ln in lines]
    tw = max(b[2] - b[0] for b in bbs)
    asc, desc = f.getmetrics(); lh = asc + desc
    im = Image.new('L', (tw + 16 * S, lh * len(lines) + 8 * S), 0)
    d2 = ImageDraw.Draw(im)
    for i, (ln, b) in enumerate(zip(lines, bbs)):
        xx = 8 * S + {'l': 0, 'c': (tw - (b[2] - b[0])) // 2, 'r': tw - (b[2] - b[0])}[align] - b[0]
        d2.text((xx, 4 * S + i * lh), ln, font=f, fill=255, stroke_width=(2 * S if bold else 0), stroke_fill=255)
    bb = im.getbbox()
    out = np.zeros((h, w), np.uint8)
    if not bb:
        return out
    im = im.crop(bb)
    nh = ih; nw = im.size[0] * ih / im.size[1]
    if nw > w:
        if w / nw >= MAXSQ:
            nw = w
        else:  # 압축 한계 → 전체 축소
            nh = max(6, round(ih * w / (nw * MAXSQ))); nw = w
    nw = max(1, min(w, round(nw))); nh = max(1, min(h, round(nh)))
    im = im.resize((nw, nh), Image.LANCZOS)
    cy = (iy0 + iy1) / 2
    oy = int(round(min(max(0, cy - nh / 2), h - nh)))
    if align == 'l':
        ox = max(0, ix0)
    elif align == 'r':
        ox = min(w, ix1) - nw
    else:
        ox = round((ix0 + ix1) / 2 - nw / 2)
    ox = int(min(max(0, ox), w - nw))
    out[oy:oy + nh, ox:ox + nw] = np.asarray(im)
    return out


def apply_box(rgba, ix, pal, e, box, ndx_trans):
    """상자 하나: 지우고(투명/단색) 한글을 RGBA 로 합성한 뒤 팔레트 최근접(알파 포함)으로 색인화."""
    from scipy import ndimage
    x, y, w, h = box['x'], box['y'], box['w'], box['h']
    opts = box.get('opt', {})
    sub = rgba[y:y + h, x:x + w].reshape(-1, 4).astype(int)
    vis = sub[sub[:, 3] > 40]
    lum = (vis[:, :3] @ np.array([3, 6, 1])) / 10 if len(vis) else np.array([255])
    fg = (255, 255, 255)
    if len(vis):
        strong = vis[(vis[:, 3] > 180)]
        if len(strong):
            sl = (strong[:, :3] @ np.array([3, 6, 1])) / 10
            top = strong[sl >= np.percentile(sl, 75)]
            fg = tuple(int(v) for v in np.median(top[:, :3], 0))
    mode = 'none'; ol = (0, 0, 0)
    if box['bg'] != 'T':
        ring = np.concatenate([rgba[max(0, y - 1), x:x + w], rgba[min(e['h'] - 1, y + h), x:x + w],
                               rgba[y:y + h, max(0, x - 1)], rgba[y:y + h, min(e['w'] - 1, x + w)]]).astype(int)
        bgc = np.median(ring[:, :3], 0)
        dist = np.sqrt(((sub[:, :3] - bgc) ** 2).sum(1))
        cand = dist[dist > 50]
        thr = np.percentile(cand, 70) if len(cand) else 50
        tx = sub[dist >= max(50, thr)]
        if len(tx):
            fg = tuple(int(v) for v in np.median(tx[:, :3], 0))
        vis = np.zeros((0, 4), int)  # 테두리 자동판별 안 함
    if len(vis):
        dark = vis[lum < 80]
        if len(dark) > 0.15 * len(vis):
            ol = tuple(int(v) for v in np.median(dark[:, :3], 0))
            mode = 'outline' if np.median(dark[:, 3]) > 180 else 'shadow'
    if 'color' in opts:
        c = opts['color']; fg = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    if opts.get('outline') == 'none':
        mode = 'none'
    elif opts.get('outline') == 'shadow':
        mode = 'shadow'
    elif 'outline' in opts:
        c = opts['outline']; ol = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)); mode = 'outline'
    pad = 1 if mode != 'none' else 0
    if box['ko'] == '<erase>':
        box = dict(box, ko='')
    ink = None if ('wrap' in opts or 'size' in opts or 'nofit' in opts or not box['ko']) else \
        box.get('ink') or measure_ink(rgba, x, y, w, h, fg, box['bg'], e)
    if ink is not None and opts.get('font', 'auto') != 'pixel' and ink[3] - ink[1] > 12:
        mask = fit_text(box['ko'], w - 2 * pad, h - 2 * pad, ink, pad, opts.get('font', 'auto'),
                        opts.get('align', 'c'), 'bold' in opts)
    elif 'wrap' in opts:
        sz = int(opts.get('size', 14))
        mask = render_block(box['ko'], w - 2 * pad, h - 2 * pad, opts.get('font', 'auto'), sz,
                            int(opts.get('lh', sz + 4)), opts.get('align', 'l'), int(opts.get('indent', 0)))
    else:
        mask = render_text(box['ko'], w - 2 * pad, h - 2 * pad, opts.get('font', 'auto'),
                           int(opts['size']) if 'size' in opts else None, opts.get('align', 'c'), 'bold' in opts)
    M0 = np.zeros((h, w), np.float32); M0[pad:h - pad, pad:w - pad] = mask / 255.0
    mg = int(opts.get('margin', 1 if box['bg'] == 'T' else 2))
    X0, Y0 = max(0, x - mg), max(0, y - mg)
    X1, Y1 = min(e['w'], x + w + mg), min(e['h'], y + h + mg)
    M = np.zeros((Y1 - Y0, X1 - X0), np.float32)
    M[y - Y0:y - Y0 + h, x - X0:x - X0 + w] = M0
    if 'amax' in opts:  # 원본 글자 알파 상한(반투명 라벨) 맞춤
        M = M * (int(opts['amax']) / 255.0)
    x, y, w, h = X0, Y0, X1 - X0, Y1 - Y0
    P = pal.astype(np.float32).copy(); P[:, 3] = np.clip(P[:, 3] * 2, 0, 255)
    # 바탕
    if box['bg'] == 'T':
        canvas = np.zeros((h, w, 4), np.float32)
    else:
        # 행마다 상자 좌우 바깥 3px 의 최빈색으로 채움(줄무늬·세로 그러데이션 보존)
        ring = np.concatenate([ix[max(0, y - 1), x:x + w], ix[min(e['h'] - 1, y + h), x:x + w],
                               ix[y:y + h, max(0, x - 1)], ix[y:y + h, min(e['w'] - 1, x + w)]])
        vals, cnt = np.unique(ring, return_counts=True)
        glob_c = vals[cnt.argmax()]
        canvas = np.zeros((h, w, 4), np.float32)
        for yy in range(h):
            side = np.concatenate([ix[y + yy, max(0, x - 3):x], ix[y + yy, x + w:min(e['w'], x + w + 3)]])
            if len(side):
                v2, c2 = np.unique(side, return_counts=True)
                canvas[yy] = P[v2[c2.argmax()]]
            else:
                canvas[yy] = P[glob_c]
        if 'fill' in opts:  # 바탕색 직접 지정(좁은 칸 등 주변 표본이 오염될 때)
            c = opts['fill']; canvas[:] = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255)

    if 'fill' in opts and box['bg'] != 'T':  # 바탕 단색 지정(주변 표본이 아이콘 등에 걸릴 때)
        c = opts['fill']; fc = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        pp = P[:, :3]; dd = ((pp - np.array(fc, np.float32)) ** 2).sum(1) + (255 - P[:, 3]) ** 2
        canvas[:] = P[int(dd.argmin())]

    def over(cv, col, a):
        a = a[..., None]
        src = np.array(list(col) + [255], np.float32)
        out_a = a * 255 + cv[..., 3:4] * (1 - a)
        rgb = (src[:3] * a * 255 + cv[..., :3] * cv[..., 3:4] * (1 - a)) / np.maximum(out_a, 1e-3)
        return np.concatenate([rgb, out_a], -1)
    if 'glow' in opts:  # 반투명 광채(스토리 자막 등)
        c = opts['glow']; gc = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        G = ndimage.gaussian_filter(ndimage.grey_dilation(M, size=(3, 3)), 1.6)
        canvas = over(canvas, gc, np.clip(G * 1.4, 0, 0.55))
    if mode == 'outline':
        O = ndimage.grey_dilation(M, size=(3, 3))
        canvas = over(canvas, ol, O)
    elif mode == 'shadow':
        Sd = ndimage.shift(ndimage.gaussian_filter(M, 0.7), (1, 1), order=1)
        canvas = over(canvas, (0, 0, 0), np.clip(Sd * 0.9, 0, 1))
    canvas = over(canvas, fg, M)
    T = canvas.reshape(-1, 4)
    wa = (T[:, 3:4] / 255.0)
    d = (((T[:, None, :3] - P[None, :, :3]) ** 2).sum(2) * wa + ((T[:, None, 3] - P[None, :, 3]) * 1.5) ** 2)
    ix[y:y + h, x:x + w] = d.argmin(1).reshape(h, w).astype(ix.dtype)


def read_spec(path, keep_empty=False):
    boxes = []
    for l in open(path, encoding='utf-8'):
        p = l.rstrip('\n').split('\t')
        if len(p) < 8 or not p[0].isdigit():
            continue
        ko = p[7].strip()
        if not ko and not keep_empty:
            continue
        opt = {}
        if len(p) > 8 and p[8].strip():
            for kv in p[8].split(','):
                kv = kv.strip()
                if '=' in kv:
                    a, b = kv.split('=', 1); opt[a.strip()] = b.strip()
                elif kv:
                    opt[kv] = True
        boxes.append(dict(id=int(p[0]), x=int(p[1]), y=int(p[2]), w=int(p[3]), h=int(p[4]), bg=p[5] or 'T',
                          jp=p[6], ko=ko, opt=opt))
    return boxes


STRIP = 16
PROTECT = {98, 99, 140}  # 오른쪽 끝을 바꾸면 멈추는 것이 확인된 서브파일



def apply_all(only=None):
    out_dir = os.path.join(R, 'work', 'gfx_patched')
    os.makedirs(out_dir, exist_ok=True)
    specs = {}
    for f in sorted(os.listdir(GDIR)):
        m = re.fullmatch(r'(\d{3})_(\d{3})\.tsv', f)
        if m:
            specs.setdefault(int(m.group(1)), []).append((int(m.group(2)), os.path.join(GDIR, f)))
    # 같은 그림(중복 텍스처)에도 같은 명세 적용
    gp = os.path.join(R, 'work', 'trans', 'tex_groups.json')
    if os.path.exists(gp):
        for g in json.load(open(gp)):
            if len(g) < 2:
                continue
            src = os.path.join(GDIR, g[0] + '.tsv')
            if os.path.exists(src):
                for other in g[1:]:
                    f2, k2 = other.split('_')
                    specs.setdefault(int(f2), []).append((int(k2), src))
    if only:
        keep = {int(o.split('_')[0]) for o in only}
        specs = {k: v for k, v in specs.items() if k in keep}
    for fid, lst in specs.items():
        d, es = load(fid)
        b = bytearray(d)
        for k, path in lst:
            if not os.path.exists(path):
                continue
            boxes = read_spec(path)
            if not boxes:
                continue
            e = es[k]
            rgba, ix, pal = tex.decode(d, e)
            ix = ix.copy()
            pal_full = (np.frombuffer(d[e['clut']:e['clut'] + (1024 if e['bpp'] == 8 else 64)], np.uint8)
                        .reshape(-1, 4)[tex._sw(256 if e['bpp'] == 8 else 16)])
            trans = int(np.argmin(pal_full[:, 3]))
            # 같은 텍스처·같은 상자 높이의 라벨은 글자 높이를 통일(가나·작은 글씨 때문에 들쭉날쭉해지지 않게)
            norm_heights(rgba, boxes, e)
            for box in boxes:
                if box['x'] < 0:  # 텍스처 가로 감김 
                    box['opt'] = dict(box['opt'], nofit=True)
                    sh = -box['x']
                    ix2 = np.roll(ix, sh, 1); rg2 = np.roll(rgba, sh, 1)
                    apply_box(rg2, ix2, pal_full, e, dict(box, x=0), trans)
                    ix[:] = np.roll(ix2, -sh, 1)
                else:
                    apply_box(rgba, ix, pal_full, e, box, trans)
            # 일부 텍스처는 오른쪽 끝 16px 을 바꾸면 게임이 멈춤(에디트·대전 화면에서 확인) → 원본 유지
            ix0 = tex.decode(d, e)[1]
            if fid in PROTECT and (ix[:, -STRIP:] != ix0[:, -STRIP:]).any():
                print('  오른쪽 끝 보호 %03d_%03d' % (fid, k))
                ix[:, -STRIP:] = ix0[:, -STRIP:]
            # 왼쪽 끝(x=0) 투명 라벨은 오른쪽 끝 16px 에서 감겨 시작 → 그 줄들만 오른쪽 끝을 투명으로(일본어 첫 글자 조각 제거).
            # 오른쪽 끝 전체를 지우면 멈추는 텍스처가 있어 라벨 줄만 지운다.
            wrapped = [(bx['y'], bx['y'] + bx['h']) for bx in boxes if bx['x'] < 0]
            for bx in (boxes if (fid, k) not in ((98, 1),) else []):  # 098_001 은 줄 단위로도 멈춤
                rng = os.environ.get('STRIPONLY_%03d_%d' % (fid, k))  # 시험: 'y0-y1'
                if rng and not (int(rng.split('-')[0]) <= bx['y'] < int(rng.split('-')[1])):
                    continue
                if 0 <= bx['x'] <= 2 and bx['ko']:
                    y0, y1 = bx['y'], bx['y'] + bx['h']
                    if any(a < y1 and y0 < b for a, b in wrapped):
                        continue
                    if bx['bg'] == 'T':
                        # 완전 투명으로 비우면 게임이 라벨 폭을 재다 멈춤 → 투명이 아닌 최소 알파 색으로
                        al = pal_full[:, 3].astype(int).copy(); al[trans] = 999; al[al == 0] = 999
                        ix[y0:y1, -STRIP:] = int(al.argmin())
                    else:  # 단색 버튼: 줄마다 그 줄 최빈색으로 채움
                        for yy in range(y0, y1):
                            v, c = np.unique(ix[yy, -STRIP:], return_counts=True)
                            ix[yy, -STRIP:] = v[c.argmax()]
            px = tex.encode_indices(e, ix)
            b[e['px']:e['px'] + len(px)] = px
            # 미리보기
            prev = pal_full.copy(); prev[:, 3] = np.clip(prev[:, 3].astype(int) * 2, 0, 255)
            img = Image.new('RGBA', (e['w'], e['h']), (30, 30, 70, 255))
            img.alpha_composite(Image.fromarray(prev[ix], 'RGBA'))
            img.convert('RGB').save(os.path.join(WDIR, 'prev_%03d_%03d.png' % (fid, k)))
        open(os.path.join(out_dir, '%03d.bin' % fid), 'wb').write(bytes(b))
    print('patched', len(specs))


if __name__ == '__main__':
    if sys.argv[1] == 'detect':
        print(detect(int(sys.argv[2]), int(sys.argv[3])))
    elif sys.argv[1] == 'apply':
        apply_all(sys.argv[2:] or None)
    elif sys.argv[1] == 'crop':
        a = [int(v) for v in sys.argv[2:8]]
        crop(*a, path=sys.argv[8])
    elif sys.argv[1] == 'show':
        fid, k = int(sys.argv[2]), int(sys.argv[3])
        d, es = load(fid)
        boxes = [(b['x'], b['y'], b['w'], b['h']) for b in read_spec(os.path.join(GDIR, '%03d_%03d.tsv' % (fid, k)), True)]
        annotate(tex.decode(d, es[k])[0], boxes, os.path.join(WDIR, '%03d_%03d.png' % (fid, k)))
