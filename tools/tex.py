# -*- coding: utf-8 -*-
"""코에이 텍스처 묶음: u32 개수 N, u32 오프셋[N](16바이트 단위), 항목 = 0x80 머리 + 픽셀 + CLUT.
머리: +4 PSM(0x13=8비트, 0x14=4비트, 0x00=32비트), +8 u16 폭, +0xA u16 높이. 픽셀은 선형, CLUT 은 RGBA32
(8비트는 CSM1 순서: 인덱스 비트3·4 교환). 알파 0x80 = 불투명."""
import struct, os, sys
import numpy as np

PSM_BPP = {0x13: 8, 0x14: 4, 0x00: 32}


def entries(d):
    if len(d) < 16:
        return None
    n = struct.unpack_from('<I', d, 0)[0]
    if not (1 <= n <= 512) or 4 + 4 * n > len(d):
        return None
    offs = struct.unpack_from('<%dI' % n, d, 4)
    out = []
    for i, o in enumerate(offs):
        b = o * 16
        if b + 0x80 > len(d):
            return None
        psm = struct.unpack_from('<I', d, b + 4)[0]
        w, h = struct.unpack_from('<HH', d, b + 8)
        if psm not in PSM_BPP or not (1 <= w <= 1024 and 1 <= h <= 1024):
            return None
        bpp = PSM_BPP[psm]
        npx = w * h * bpp // 8
        ncl = {8: 1024, 4: 64, 32: 0}[bpp]
        end = b + 0x80 + npx + ncl
        nxt = offs[i + 1] * 16 if i + 1 < n else len(d)
        if end > nxt + 16 or end > len(d):
            return None
        out.append(dict(off=b, psm=psm, w=w, h=h, bpp=bpp, px=b + 0x80, clut=b + 0x80 + npx, end=end))
    return out


def _sw(n):
    idx = np.arange(n)
    if n == 256:
        return (idx & 0xE7) | ((idx & 0x08) << 1) | ((idx & 0x10) >> 1)
    return idx


def decode(d, e):
    w, h, bpp = e['w'], e['h'], e['bpp']
    if bpp == 32:
        a = np.frombuffer(d[e['px']:e['px'] + w * h * 4], np.uint8).reshape(h, w, 4).copy()
        a[..., 3] = np.clip(a[..., 3].astype(int) * 2, 0, 255)
        return a, None, None
    if bpp == 8:
        ix = np.frombuffer(d[e['px']:e['px'] + w * h], np.uint8).reshape(h, w)
        pal = np.frombuffer(d[e['clut']:e['clut'] + 1024], np.uint8).reshape(256, 4)[_sw(256)].copy()
    else:
        raw = np.frombuffer(d[e['px']:e['px'] + w * h // 2], np.uint8)
        ix = np.empty(w * h, np.uint8); ix[0::2] = raw & 15; ix[1::2] = raw >> 4
        ix = ix.reshape(h, w)
        pal = np.frombuffer(d[e['clut']:e['clut'] + 64], np.uint8).reshape(16, 4).copy()
    pal2 = pal.copy(); pal2[:, 3] = np.clip(pal[:, 3].astype(int) * 2, 0, 255)
    return pal2[ix], ix, pal


def encode_indices(e, ix):
    """인덱스 배열 → 픽셀 바이트"""
    if e['bpp'] == 8:
        return ix.astype(np.uint8).tobytes()
    f = ix.reshape(-1).astype(np.uint8)
    return bytes((f[0::2] | (f[1::2] << 4)).astype(np.uint8))


if __name__ == '__main__':
    from PIL import Image
    R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    out = os.path.join(R, 'work', 'tex')
    os.makedirs(out, exist_ok=True)
    tot = 0
    for f in sorted(os.listdir(os.path.join(R, 'work', 'data'))):
        p = os.path.join(R, 'work', 'data', f)
        d = open(p, 'rb').read()
        es = entries(d)
        if not es:
            continue
        for k, e in enumerate(es):
            img = decode(d, e)[0]
            Image.fromarray(img, 'RGBA').save(os.path.join(out, '%s_%03d_%dx%d.png' % (f[:3], k, e['w'], e['h'])))
            tot += 1
    print('textures', tot)
