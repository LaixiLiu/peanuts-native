# Kha's Haxe serialized shader records in main's data: the Switch port of a Kha/HTML5 engine keeps its NVN shaders in the static kha.Shaders object, written
# into main's rodata as Haxe serialized strings. Each record is a Haxe base64 string 's<length>:<data>' whose decoded bytes are u32 control length, the NVN
# control section (CTL_MAGIC), u32 code length, the code area (GFX_MAGIC), then the uniform names. One stage each; a shader name or attribute is not in the
# record (the uniform names only), so every one is a program of one stage.
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
import re
import struct

TAG = '#KHA@'
KIND = 'Kha NVN shaders'
SINGLE_STAGE = (TAG,)
CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789%:'
STR = re.compile(rb's(\d+):')
ALPHA = frozenset(CHARS.encode())


def b64(s):
    """Haxe's Base64 alphabet ('%' for '+', ':' for '/'): 4 characters give 3 bytes, a 2- or 3-character tail gives 1 or 2 bytes"""
    out = bytearray(); i = 0; n = len(s)
    while i + 4 <= n:
        c0, c1, c2, c3 = CHARS.index(s[i]), CHARS.index(s[i + 1]), CHARS.index(s[i + 2]), CHARS.index(s[i + 3])
        out += bytes(((c0 << 2) | (c1 >> 4), ((c1 & 15) << 4) | (c2 >> 2), ((c2 & 3) << 6) | c3)); i += 4
    if n - i == 2: out.append((CHARS.index(s[i]) << 2) | (CHARS.index(s[i + 1]) >> 4))
    elif n - i == 3:
        c0, c1, c2 = CHARS.index(s[i]), CHARS.index(s[i + 1]), CHARS.index(s[i + 2])
        out += bytes(((c0 << 2) | (c1 >> 4), ((c1 & 15) << 4) | (c2 >> 2)))
    return bytes(out)


def scan_main(ss, img, label):
    """The NVN shader records of main's Haxe string table (found on CrossCode: 6 records, 3 pixel and 3 vertex). A main without 'kha.Shaders' at all is not one"""
    if b'kha.Shaders' not in img: return []
    out = []
    for m in STR.finditer(img):
        n, i = int(m.group(1)), m.end()
        s = img[i:i + n]
        if len(s) != n or not all(c in ALPHA for c in s): continue   # the declared length, then only base64 characters: the next string starts right after
        d = b64(s.decode('ascii'))
        if len(d) < 8: continue
        own = struct.unpack_from('<I', d, 0)[0]
        if not 0x760 <= own <= len(d) - 8: continue
        ctl = d[4:4 + own]
        if ctl[:4] != ss.CTL_MAGIC: continue
        ncode = struct.unpack_from('<I', d, 4 + own)[0]
        code = d[8 + own:8 + own + ncode]
        if len(code) != ncode or code[:4] != ss.GFX_MAGIC: continue
        st = ss.glslc_stage(ctl, code)
        if not st or ss.check(label, st, ctl, code): continue
        out.append((f'{label}{TAG}{m.start():#x}', st, ctl, code))
    return out
