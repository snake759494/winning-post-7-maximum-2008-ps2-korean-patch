# -*- coding: utf-8 -*-
"""WP7DATA.DAT 서브파일 색인(ELF VA 0x558A30, 12B: 섹터,크기,0) 읽기/추출"""
import struct, os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.join(HERE,'..')
ELF=os.path.join(ROOT,'work','orig','SLPM_669.50')
DAT=os.path.join(ROOT,'work','orig','WP7DATA.DAT')
TAB_F=0x558A30-0x100000+0x80
def index(elf=None):
    e=elf or open(ELF,'rb').read(); r=[]
    for i in range(617):
        a,b,c=struct.unpack_from('<3I',e,TAB_F+12*i); r.append((a,b))
    return r
def read(i,f=None):
    idx=index(); a,b=idx[i]
    with open(DAT,'rb') as fh: fh.seek(a*2048); return fh.read(b)
if __name__=='__main__':
    out=os.path.join(ROOT,'work','data'); os.makedirs(out,exist_ok=True)
    idx=index()
    with open(DAT,'rb') as fh:
        for i,(a,b) in enumerate(idx):
            fh.seek(a*2048); open(os.path.join(out,'%03d.bin'%i),'wb').write(fh.read(b))
