# -*- coding: utf-8 -*-
"""SLPM_669.50 MIPS(R5900) 역어셈블/참조 탐색 도구. VA = 파일오프셋 - 0x80 + 0x100000"""
import struct, sys, os
import capstone
HERE=os.path.dirname(os.path.abspath(__file__))
ELF=os.path.join(HERE,'..','work','orig','SLPM_669.50')
BV,BF=0x100000,0x80
REG=["zero","at","v0","v1","a0","a1","a2","a3","t0","t1","t2","t3","t4","t5","t6","t7","s0","s1","s2","s3","s4","s5","s6","s7","t8","t9","k0","k1","gp","sp","fp","ra"]
_d=None
def data():
    global _d
    if _d is None: _d=open(ELF,'rb').read()
    return _d
def f2v(o): return o-BF+BV
def v2f(v): return v-BV+BF
md=capstone.Cs(capstone.CS_ARCH_MIPS,capstone.CS_MODE_MIPS64+capstone.CS_MODE_LITTLE_ENDIAN)
def dis(va,n=40,out=print):
    d=data()
    for k in range(n):
        a=va+4*k;o=v2f(a);w=struct.unpack_from('<I',d,o)[0]
        ins=None
        if (w>>26) not in (0x1c,0x1e,0x1f): ins=next(md.disasm_lite(d[o:o+4],a),None)
        if ins: out('%08X  %08X  %-8s %s'%(a,w,ins[2],ins[3]))
        else: out('%08X  %08X  .r5900'%(a,w))
def refs(target,lo=0x100000,hi=None):
    """lui/addiu|ori|lw|sw 등으로 target 주소를 만드는 곳"""
    d=data();txt_end=v2f(0x100000+4732800) if hi is None else v2f(hi)
    res=[];last={}
    for o in range(BF,txt_end,4):
        w=struct.unpack_from('<I',d,o)[0];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;imm=w&0xffff
        if op==0x0f: last[rt]=(imm<<16,o)
        elif rs in last and op in (0x09,0x0d,0x23,0x2b,0x21,0x25,0x24,0x20,0x29,0x28,0x37,0x3f,0x1e,0x1f,0x31,0x39):
            base,lo_o=last[rs]
            s=imm-0x10000 if (imm&0x8000 and op!=0x0d) else imm
            v=(base+s)&0xffffffff
            if v==target and o-lo_o<0x200: res.append(f2v(o))
    return res
if __name__=='__main__':
    if sys.argv[1]=='dis': dis(int(sys.argv[2],16),int(sys.argv[3]) if len(sys.argv)>3 else 40)
    elif sys.argv[1]=='refs':
        for a in refs(int(sys.argv[2],16)): print('%08X'%a)
