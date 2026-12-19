"""shader_split: Kha's Haxe serialized shader records in main (ssr_kha_main, a main reader of shader_readers.py): a 's<length>:<data>' Haxe base64 string holding
control length, NVN control section, code length and code area is read as one single-stage shader; a main without 'kha.Shaders', a string whose declared length
does not match, or one whose bytes are not an NVN record give nothing. No game files needed."""
import os
import struct
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'packer'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '010029B0118E8000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
import ssr_kha_main
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had


def shader(stage_bits=5, code_size=0x100, ctl_size=0x8f0):
    code = bytearray(code_size); code[:4] = ss.GFX_MAGIC; struct.pack_into('<I', code, 0x30, stage_bits << 10)
    ctl = bytearray(ctl_size); ctl[:4] = ss.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, ctl_size); struct.pack_into('<I', ctl, 0x704, code_size)
    return bytes(ctl), bytes(code)


def h64(data):
    """Haxe's Base64 alphabet: '%' for '+', ':' for '/'"""
    out = []
    for i in range(0, len(data), 3):
        b = data[i:i + 3]; n = len(b)
        v = (b[0] << 16) | ((b[1] if n > 1 else 0) << 8) | (b[2] if n > 2 else 0)
        out.append(ssr_kha_main.CHARS[(v >> 18) & 63] + ssr_kha_main.CHARS[(v >> 12) & 63])
        if n > 1: out.append(ssr_kha_main.CHARS[(v >> 6) & 63])
        if n > 2: out.append(ssr_kha_main.CHARS[v & 63])
    return ''.join(out)


def record(ctl, code): return struct.pack('<I', len(ctl)) + ctl + struct.pack('<I', len(code)) + code + b'\x02\xffresult_color0\0'


def string_of(d, declared=None):
    s = h64(d)
    return f's{len(s) if declared is None else declared}:{s}'.encode('ascii')


def main_shaders(img, label): return ss.shader_readers.scan_main(ss._SS, img, label)   # as split_once asks


class KhaMain(unittest.TestCase):
    def test_haxe_base64(self):
        for raw in (b'', b'\0', b'\xff', b'abc', bytes(range(256)), b'\xfb\xef\xbe'):
            self.assertEqual(ssr_kha_main.b64(h64(raw)), raw)

    def test_records_are_read(self):
        ctl, code = shader()
        rec = record(ctl, code)
        img = b'kha.Shaders' + b'\0' * 0x20 + string_of(rec) + b'\0' * 0x20
        got = main_shaders(img, 'main')
        self.assertEqual(len(got), 1)
        label, st, c, k = got[0]
        self.assertEqual(label, f'main#KHA@{img.index(string_of(rec)):#x}')
        self.assertEqual((st, c, k), ('ps', ctl, code))
        self.assertIn('#KHA@', ss.SINGLE_STAGE, 'Kha shaders are single-stage programs')

    def test_vertex_and_pixel(self):
        vctl, vcode = shader(1, 0x200, 0xa28); pctl, pcode = shader(5, 0x100, 0x8f0)
        img = b'kha.Shaders' + string_of(record(vctl, vcode)) + b'x' + string_of(record(pctl, pcode))
        got = main_shaders(img, 'main')
        self.assertEqual([(st, c, k) for _, st, c, k in got], [('vs', vctl, vcode), ('ps', pctl, pcode)])

    def test_other_mains_give_nothing(self):
        ctl, code = shader()
        s = string_of(record(ctl, code))
        self.assertEqual(main_shaders(b'\0' * 64 + s, 'main'), [], 'no kha.Shaders in main')
        self.assertEqual(main_shaders(b'kha.Shaders' + string_of(record(ctl, code), declared=len(h64(record(ctl, code))) + 4) + b'\0' * 16, 'main'), [], 'declared length differs')
        bad = bytearray(record(ctl, code)); bad[4:8] = b'\0\0\0\0'
        self.assertEqual(main_shaders(b'kha.Shaders' + string_of(bytes(bad)), 'main'), [], 'not an NVN control section')
        self.assertEqual(main_shaders(b'kha.Shaders' + string_of(b'x' * 0x900), 'main'), [], 'not a record at all')
        self.assertEqual(main_shaders(b'kha.Shaders s9999:' + h64(record(ctl, code)).encode('ascii')[:200], 'main'), [], 'a string cut short')


if __name__ == '__main__':
    unittest.main()
