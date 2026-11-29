# -*- coding: utf-8 -*-
"""ISO9660 패치: 원본 ISO 를 복사한 뒤 파일 내용을 바꾼다.
새 크기가 원래 차지하던 섹터(다음 파일 시작 전까지) 안이면 제자리에, 아니면 이미지 끝에 붙이고
디렉터리 레코드(LBA·크기)와 PVD 볼륨 크기를 고친다. 파일은 게임이 이름으로 찾으므로 옮겨도 된다."""
import os, shutil, struct

SEC = 2048


def walk(f):
    f.seek(16 * SEC)
    pvd = f.read(SEC)
    root = pvd[156:156 + 34]
    out = {}

    def rd(lba, size, path):
        f.seek(lba * SEC)
        data = f.read(size)
        pos = 0
        while pos < size:
            ln = data[pos]
            if ln == 0:
                pos = (pos // SEC + 1) * SEC
                continue
            rec = data[pos:pos + ln]
            el, es = struct.unpack_from('<I', rec, 2)[0], struct.unpack_from('<I', rec, 10)[0]
            fl = rec[25]
            nl = rec[32]
            name = rec[33:33 + nl]
            if name not in (b'\x00', b'\x01'):
                nm = name.decode('ascii')
                full = path + '/' + nm
                if fl & 2:
                    rd(el, es, full)
                else:
                    out[full.split(';')[0].upper()] = dict(rec_off=lba * SEC + pos, lba=el, size=es)
            pos += ln
    rd(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '')
    return out


def patch(src, dst, files, log=print):
    """files: {'/WP7MSG.DAT': bytes, ...}"""
    if os.path.abspath(src) != os.path.abspath(dst):
        shutil.copyfile(src, dst)
    with open(dst, 'r+b') as f:
        ents = walk(f)
        starts = sorted(e['lba'] for e in ents.values())
        f.seek(0, 2)
        end_sec = (f.tell() + SEC - 1) // SEC
        f.seek(16 * SEC + 80)
        vol = struct.unpack('<I', f.read(4))[0]
        end_sec = max(end_sec, vol)
        for path, data in files.items():
            e = ents[path.upper()]
            nxt = min([s for s in starts if s > e['lba']] + [end_sec])
            cap = (nxt - e['lba']) * SEC
            if len(data) <= cap:
                lba = e['lba']
            else:
                lba = end_sec
                end_sec += (len(data) + SEC - 1) // SEC
                log('  %s -> LBA %d 로 이동 (%d > %d)' % (path, lba, len(data), cap))
            f.seek(lba * SEC)
            f.write(data)
            pad = (-len(data)) % SEC
            if pad:
                f.write(b'\0' * pad)
            ro = e['rec_off']
            f.seek(ro + 2); f.write(struct.pack('<I', lba) + struct.pack('>I', lba))
            f.seek(ro + 10); f.write(struct.pack('<I', len(data)) + struct.pack('>I', len(data)))
        f.seek(0, 2)
        tot = (f.tell() + SEC - 1) // SEC
        if f.tell() % SEC:
            f.write(b'\0' * (SEC - f.tell() % SEC))
        f.seek(16 * SEC + 80)
        f.write(struct.pack('<I', tot) + struct.pack('>I', tot))
