# -*- coding: utf-8 -*-
"""WP7 글꼴(WP7DATA 서브파일 001): 24x24 4bpp(하위 니블=왼쪽), 288B/자"""
import numpy as np
from PIL import Image
GW=GH=24; GB=288
def glyph(b,i):
    a=np.frombuffer(b[i*GB:(i+1)*GB],np.uint8)
    p=np.empty(576,np.uint8);p[0::2]=a&15;p[1::2]=a>>4
    return p.reshape(24,24)
def sheet(b,start,count,cols=32,out='sheet.png'):
    rows=(count+cols-1)//cols
    im=np.full((rows*26,cols*26),40,np.uint8)
    for k in range(count):
        g=glyph(b,start+k); r,c=divmod(k,cols)
        im[r*26:r*26+24,c*26:c*26+24]=g*17
    Image.fromarray(im).save(out)
