# List file names inside a remote RAR (v4/v5) using HTTP range requests only.
import sys, struct, urllib.request, collections
url, cap = sys.argv[1], int(sys.argv[2])
def get(off, n):
    req = urllib.request.Request(url, headers={'Range': f'bytes={off}-{off+n-1}', 'User-Agent': 'curl/8'})
    return urllib.request.urlopen(req, timeout=30).read()
def vint(b, p):
    r = s = 0
    while True:
        c = b[p]; p += 1; r |= (c & 0x7F) << s; s += 7
        if c < 0x80: return r, p
names = []; OUT = open(sys.argv[3], "w")
sig = get(0, 8)
if sig[:7] == b'Rar!\x1a\x07\x01':
    pos = 8
    while len(names) < cap:
        b = get(pos, 4096)
        if len(b) < 8: break
        hsize, p = vint(b, 4); hstart = p
        htype, p = vint(b, p); hflags, p = vint(b, p)
        extra = data = 0
        if hflags & 1: extra, p = vint(b, p)
        if hflags & 2: data, p = vint(b, p)
        if htype == 4: names.append('<ENCRYPTED HEADERS>'); break
        if htype == 5: break
        if htype == 2:
            ff, p = vint(b, p); usize, p = vint(b, p); _, p = vint(b, p)
            if ff & 2: p += 4
            if ff & 4: p += 4
            _, p = vint(b, p); _, p = vint(b, p); nl, p = vint(b, p)
            names.append((b[p:p+nl].decode("utf-8", "replace"), usize, bool(ff & 1))); print(names[-1][0], usize, flush=True, file=OUT)
        pos = pos + hstart + hsize + data
elif sig[:7] == b'Rar!\x1a\x07\x00':
    pos = 7
    while len(names) < cap:
        b = get(pos, 4096)
        if len(b) < 7: break
        crc, typ, flags, hsize = struct.unpack_from('<HBHH', b, 0)
        add = struct.unpack_from('<I', b, 7)[0] if flags & 0x8000 else 0
        if typ == 0x73 and flags & 0x80: names.append('<ENCRYPTED HEADERS>'); break
        if typ == 0x7B: break
        if typ == 0x74:
            pack, unp = struct.unpack_from('<II', b, 7)
            nsize = struct.unpack_from('<H', b, 26)[0]
            npos = 32 + (8 if flags & 0x100 else 0)
            if flags & 0x100:
                hp, hu = struct.unpack_from('<II', b, 32); pack |= hp << 32; unp |= hu << 32
            nm = b[npos:npos+nsize].split(b'\0')[0].decode('latin-1')
            names.append((nm, unp, (flags & 0xE0) == 0xE0)); add = pack
        pos += hsize + add
else:
    print('not a RAR:', sig); sys.exit()
files = [n for n in names if isinstance(n, tuple) and not n[2]]
print(f'listed {len(names)} entries ({"capped" if len(names)>=cap else "complete"})')
exts = collections.Counter(n[0].rsplit('.',1)[-1].lower() for n in files if '.' in n[0].split('\\')[-1].split('/')[-1])
print('extensions:', exts.most_common(12))
wil = [n[0] for n in files if n[0].lower().endswith(('.wil','.wzl','.lib'))]
print('image libs sample:', wil[:25])
print('dirs:', sorted({n[0].replace('\\','/').rsplit('/',1)[0] for n in files if '/' in n[0].replace('\\','/')})[:20])
