"""List presets of an SF2/SF3 file: python3 sfinfo.py <file> [filter]."""
import struct, sys

def presets(path):
    f = open(path, 'rb')
    assert f.read(4) == b'RIFF'
    f.read(4); assert f.read(4) == b'sfbk'
    out = []
    while True:
        h = f.read(8)
        if len(h) < 8: break
        cid, size = h[:4], struct.unpack('<I', h[4:])[0]
        if cid == b'LIST':
            typ = f.read(4)
            if typ == b'pdta':
                end = f.tell() + size - 4
                while f.tell() < end:
                    sh = f.read(8); sid, ssz = sh[:4], struct.unpack('<I', sh[4:])[0]
                    data = f.read(ssz)
                    if sid == b'phdr':
                        for i in range(0, len(data) - 38, 38):
                            name = data[i:i+20].split(b'\0')[0].decode('latin1')
                            prog, bank = struct.unpack('<HH', data[i+20:i+24])
                            out.append((bank, prog, name))
                    if ssz % 2: f.read(1)
                break
            f.seek(size - 4, 1)
        else:
            f.seek(size + (size % 2), 1)
    return out

if __name__ == '__main__':
    flt = sys.argv[2].lower() if len(sys.argv) > 2 else ''
    for b, p, n in presets(sys.argv[1]):
        if flt in n.lower():
            print(f'{b:3d}:{p:3d}  {n}')
