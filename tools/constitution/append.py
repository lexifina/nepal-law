"""Puts the Nepali text of the Constitution of Nepal (नेपालको संविधान) back in संविधान/ (append-only: one new commit
on top of main).

    python -X utf8 tools/constitution/append.py --repo DIR [--pdf FILE] [--dry-run]

Why: on 2026-11-16 the commit of भूमि सम्बन्धी केही नेपाल ऐन संशोधन गर्ने अध्यादेश, २०८३ (fdba7e9) was written into
संविधान/, the Constitution's folder: it replaced धारा १-६ and the preamble with the ordinance's sections and removed
धारा ७-३०८ and the schedules. This script rebuilds the Constitution's current text from the official source and
commits it as a correction (Kind: correction, Corrects: ne-sambidhan-2072 2026-10-13..), so that tools/on.py reads
the Constitution again from the day the ordinance's text took its place.

Source: the Nepal Law Commission's consolidated Nepali text (https://lawcommission.gov.np/content/13437/, the PDF
"नेपालको संविधान unicode भाद्र २०८१", sha256 checked below), which lists two amendments: नेपालको संविधान (पहिलो संशोधन),
२०७२ (authenticated 2072-11-16) and नेपालको संविधान (दोस्रो संशोधन), २०७७ (authenticated 2077-03-04 = 2020-06-18).

1. The PDF is downloaded (or read from --pdf) and its sha256 checked.
2. Its text is read by glyph id, not through its ToUnicode maps, which are wrong for several Kalimati glyphs (ि, ह,
   त, व and others). Each glyph is decoded through the embedded font's own cmap and GSUB lookups (half forms, reph,
   below-base ra, conjuncts) and put back into logical order: ि after its consonant cluster, reph before it. A space
   glyph right after a half form is the source's ZERO WIDTH JOINER. A few glyphs of the legacy Preeti font are mixed
   into the text and are read as they print: m (the hook that makes प into फ), ¥ (र्‍), « (्र) and ( (९). A reph
   printed over इ reads as ई. Running heads, page numbers (marked as artifacts), amendment markers and their
   footnotes are left out.
3. The text is split as the repository's builder split it: preamble.md (one paragraph), art-001.md to art-308.md
   ("# धारा N. heading", then one line per clause, proviso or explanation) and schedules.md (the PDF's own lines).
   Part headings (भाग) and the cover table are not kept, as before.
4. संविधान/ is rewritten (README.md included) and committed with git, unless --dry-run: the author is the latest
   amending act, dated noon Asia/Kathmandu on its in-force day; the committer is Lexifina, dated now.

Standard library only.
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import struct
import subprocess
import sys
import urllib.request
import zlib
from pathlib import Path

PAGE = 'https://lawcommission.gov.np/content/13437/nepal-s-constitution/'
PDF = ('https://giwmscdnone.gov.np/media/pdf_upload/%E0%A4%A8%E0%A5%87%E0%A4%AA%E0%A4%BE%E0%A4%B2%E0%A4%95%E0%A5%8B%20'
       '%E0%A4%B8_%E0%A4%82%E0%A4%B5%E0%A4%BF%E0%A4%A7%E0%A4%BE%E0%A4%A8%20unicode%20%E0%A4%AD%E0%A4%BE%E0%A4%A6%E0%A5%8D'
       '%E0%A4%B0%20%E0%A5%A8%E0%A5%A6%E0%A5%AE%E0%A5%A7_mtbuyjt.pdf')
SHA256 = '5110a034bd4e37d5970a9515a4f9d937614b47509082642542aa3c004d1ff6b4'
RETRIEVED = '2026-12-10'
FOLDER = 'संविधान'
ACT_ID = 'ne-sambidhan-2072'
AMENDMENT = 'नेपालको संविधान (दोस्रो संशोधन), २०७७'
AUTHOR_EMAIL = 'ne-amending-act-2020-06-18-d1ddf36f@lawcommission.gov.np.invalid'  # as in commit 227306d
IN_FORCE = '2020-06-18'
SUPERSEDES = 'fdba7e9bca8732f07109f10bc3bffe924c957a48'
WRONG_FROM = '2026-10-13'   # the In-force day of the ordinance's commit
DIG = '०१२३४५६७८९'

# ---------------------------------------------------------------- PDF objects

def pdf_objects(data: bytes) -> dict[int, bytes]:
    objs = {}
    for m in re.finditer(rb'(?<![0-9])(\d+)\s+(\d+)\s+obj\b', data):
        objs[int(m.group(1))] = data[m.end():data.find(b'endobj', m.end())]
    for raw in list(objs.values()):
        if b'/ObjStm' in raw[:300]:
            d, s = stream(raw)
            first = int(re.search(rb'/First\s+(\d+)', d).group(1))
            n = int(re.search(rb'/N\s+(\d+)', d).group(1))
            hdr = s[:first].split()
            for i in range(n):
                num, off = int(hdr[2 * i]), int(hdr[2 * i + 1])
                end = int(hdr[2 * i + 3]) if i + 1 < n else len(s) - first
                objs.setdefault(num, s[first + off:first + end])
    return objs


def stream(raw: bytes) -> tuple[bytes, bytes | None]:
    i = raw.find(b'stream')
    if i < 0:
        return raw, None
    j = i + 6
    j += 2 if raw[j:j + 2] == b'\r\n' else 1 if raw[j:j + 1] in (b'\n', b'\r') else 0
    d, s = raw[:i], raw[j:raw.rfind(b'endstream')]
    if b'/FlateDecode' in d:
        s = zlib.decompressobj().decompress(s)
    return d, s


def ref(d: bytes, key: bytes) -> int | None:
    m = re.search(rb'/' + key + rb'\s*(\d+)\s+0\s+R', d)
    return int(m.group(1)) if m else None

# ---------------------------------------------------------------- TrueType: cmap and GSUB

def tables(s: bytes) -> dict[str, bytes]:
    n = struct.unpack('>H', s[4:6])[0]
    out = {}
    for i in range(n):
        tag, _, off, ln = struct.unpack('>4sIII', s[12 + 16 * i:28 + 16 * i])
        out[tag.decode()] = s[off:off + ln]
    return out


def cmap(t: dict) -> dict[int, str]:
    """{glyph: character} from the font's Unicode/symbol cmaps (formats 4 and 12)."""
    c = t['cmap']
    n = struct.unpack('>H', c[2:4])[0]
    found: dict[tuple, dict] = {}
    for i in range(n):
        pid, eid, off = struct.unpack('>HHI', c[4 + 8 * i:12 + 8 * i])
        fmt = struct.unpack('>H', c[off:off + 2])[0]
        m = found.setdefault((pid, eid), {})
        if fmt == 4:
            segx2 = struct.unpack('>H', c[off + 6:off + 8])[0]
            sc = segx2 // 2
            b = off + 14
            ends = struct.unpack('>%dH' % sc, c[b:b + segx2])
            b += segx2 + 2
            starts = struct.unpack('>%dH' % sc, c[b:b + segx2])
            b += segx2
            deltas = struct.unpack('>%dh' % sc, c[b:b + segx2])
            b += segx2
            ro = b
            ros = struct.unpack('>%dH' % sc, c[b:b + segx2])
            for k in range(sc):
                for ch in range(starts[k], ends[k] + 1):
                    if ch == 0xFFFF:
                        continue
                    if ros[k] == 0:
                        g = (ch + deltas[k]) & 0xFFFF
                    else:
                        a = ro + 2 * k + ros[k] + 2 * (ch - starts[k])
                        g = struct.unpack('>H', c[a:a + 2])[0]
                        g = (g + deltas[k]) & 0xFFFF if g else 0
                    if g:
                        m[ch] = g
        elif fmt == 12:
            ng = struct.unpack('>I', c[off + 12:off + 16])[0]
            for k in range(ng):
                a, b2, g = struct.unpack('>III', c[off + 16 + 12 * k:off + 28 + 12 * k])
                for ch in range(a, b2 + 1):
                    m[ch] = g + ch - a
    out: dict[int, str] = {}
    for key in ((3, 10), (3, 1), (0, 3), (0, 0), (3, 0)):
        for ch, g in found.get(key, {}).items():
            out.setdefault(g, chr(ch))
    return out


def coverage(d: bytes, off: int) -> list[int]:
    fmt, n = struct.unpack('>HH', d[off:off + 4])
    if fmt == 1:
        return list(struct.unpack('>%dH' % n, d[off + 4:off + 4 + 2 * n]))
    out = []
    for i in range(n):
        s, e, _ = struct.unpack('>HHH', d[off + 4 + 6 * i:off + 10 + 6 * i])
        out += range(s, e + 1)
    return out


def gsub(t: dict) -> tuple[list, dict]:
    """([(lookup, type, input glyphs, output glyphs)] for single, multiple and ligature substitutions,
    {lookup: {feature tags}})."""
    g = t.get('GSUB')
    if not g:
        return [], {}
    fl, ll = struct.unpack('>HH', g[6:10])
    feats: dict[int, set] = {}
    for i in range(struct.unpack('>H', g[fl:fl + 2])[0]):
        tag, off = struct.unpack('>4sH', g[fl + 2 + 6 * i:fl + 8 + 6 * i])
        cnt = struct.unpack('>H', g[fl + off + 2:fl + off + 4])[0]
        for li in struct.unpack('>%dH' % cnt, g[fl + off + 4:fl + off + 4 + 2 * cnt]):
            feats.setdefault(li, set()).add(tag.decode())
    res = []
    for li in range(struct.unpack('>H', g[ll:ll + 2])[0]):
        lo = ll + struct.unpack('>H', g[ll + 2 + 2 * li:ll + 4 + 2 * li])[0]
        typ, _, sn = struct.unpack('>HHH', g[lo:lo + 6])
        for si in range(sn):
            so = lo + struct.unpack('>H', g[lo + 6 + 2 * si:lo + 8 + 2 * si])[0]
            ty = typ
            if ty == 7:
                ty, eo = struct.unpack('>HI', g[so + 2:so + 8])
                so += eo
            fmt = struct.unpack('>H', g[so:so + 2])[0]
            if ty not in (1, 2, 4):
                continue
            cov = coverage(g, so + struct.unpack('>H', g[so + 2:so + 4])[0])
            if ty == 1 and fmt == 1:
                dl = struct.unpack('>h', g[so + 4:so + 6])[0]
                res += [(li, 1, (x,), ((x + dl) & 0xFFFF,)) for x in cov]
                continue
            cnt = struct.unpack('>H', g[so + 4:so + 6])[0]
            offs = struct.unpack('>%dH' % cnt, g[so + 6:so + 6 + 2 * cnt])
            if ty == 1:
                res += [(li, 1, (x,), (y,)) for x, y in zip(cov, offs)]
                continue
            for x, o in zip(cov, offs):
                sq = so + o
                if ty == 2:
                    gc = struct.unpack('>H', g[sq:sq + 2])[0]
                    res.append((li, 2, (x,), struct.unpack('>%dH' % gc, g[sq + 2:sq + 2 + 2 * gc])))
                    continue
                for j in range(struct.unpack('>H', g[sq:sq + 2])[0]):
                    lo2 = sq + struct.unpack('>H', g[sq + 2 + 2 * j:sq + 4 + 2 * j])[0]
                    lig, cc = struct.unpack('>HH', g[lo2:lo2 + 4])
                    res.append((li, 4, (x,) + struct.unpack('>%dH' % (cc - 1), g[lo2 + 4:lo2 + 2 + 2 * cc]), (lig,)))
    return res, feats

# ---------------------------------------------------------------- Devanagari: glyphs to logical text

REPH, IM, ZWJ, HAL, RA = 'REPH', 'IM', '‍', '्', 'र'
CONS = {chr(c) for c in range(0x915, 0x93A)} | {chr(c) for c in range(0x958, 0x960)}
SIGNS = set('ािीुूृॄॅॆेैॉॊोौ'
            'ँंः़॒॑')


class Font:
    """Glyph id -> units, read back through the embedded font's own cmap and GSUB. A unit is a string, REPH, IM (the
    pre-base i sign) or ('HALF', text) for a half form."""

    def __init__(self, data: bytes):
        t = tables(data)
        self.cmap = cmap(t)
        rules, feats = gsub(t)
        self.rules: dict[int, list] = {}
        for li, kind, ins, outs in rules:
            if len(outs) == 1 and outs[0] not in self.cmap:
                self.rules.setdefault(outs[0], []).append((kind, ins, feats.get(li, set())))
        self.memo: dict[int, list] = {}

    def units(self, g: int, depth: int = 0) -> list:
        if g in self.memo:
            return self.memo[g]
        if g in self.cmap:
            c = self.cmap[g]
            u = [IM] if c == 'ि' else [c]
        elif g in self.rules and depth < 20:
            kind, ins, f = self.rules[g][0]
            if 'rphf' in f:
                u = [REPH]
            elif 'blwf' in f:
                u = [HAL + RA]
            elif 'half' in f:
                u = [('HALF', ''.join(text(self.units(x, depth + 1)) for x in ins))]
            elif kind in (1, 2):
                u = self.units(ins[0], depth + 1)
            else:
                u, half = [], False
                for x in ins:
                    for y in self.units(x, depth + 1):
                        if isinstance(y, tuple):
                            half, y = True, y[1]
                        if u and y not in (REPH, IM) and u[-1] not in (REPH, IM):
                            u[-1] += y
                        else:
                            u.append(y)
                # a half form under a below-base ra is the half form of the conjunct with ra
                u = [y if y in (REPH, IM) else y.replace(HAL + HAL + RA, HAL + RA + HAL) for y in u]
                if half and len(u) == 1 and u[0].endswith(HAL):
                    u = [('HALF', u[0])]
        else:
            raise ValueError(f'glyph {g} has no cmap entry and no GSUB rule')
        self.memo[g] = u
        return u


def text(us: list) -> str:
    return ''.join(RA + HAL if x == REPH else 'ि' if x == IM else x[1] if isinstance(x, tuple) else x for x in us)


def logical(units: list) -> str:
    """Visual-order units of one line -> logical Unicode text."""
    fixed = []
    for u in units:
        fixed.append(ZWJ if u == ' ' and fixed and isinstance(fixed[-1], tuple) else u)
    units, out, i, n = fixed, [], 0, len(fixed)
    while i < n:
        u = units[i]
        if u == IM:   # the i sign is drawn before its consonant cluster
            j, cl = i + 1, []
            while j < n:
                v = units[j]
                if v in (REPH, IM):
                    break
                cl.append(v)
                j += 1
                if isinstance(v, tuple) or v == ZWJ or (len(v) > 1 and v.endswith(HAL)):
                    continue
                while j < n and units[j] in (HAL + RA, '़'):
                    cl.append(units[j])
                    j += 1
                break
            out.extend(text(cl) + 'ि')
            i = j
            continue
        if u == REPH and out and out[-1] in ('इ', 'ई'):
            out[-1] = 'ई'   # a reph printed over i reads as ii
            i += 1
            continue
        if u in (REPH, 'RAKAR'):
            k = len(out)
            while k > 0 and out[k - 1] in SIGNS:
                k -= 1
            if u == 'RAKAR':
                out[k:k] = [HAL, RA]
                i += 1
                continue
            if k > 0 and out[k - 1] in CONS:   # the reph is drawn after the cluster it begins
                k -= 1
                while k >= 2:
                    m = k - 1
                    if out[m] == ZWJ:
                        m -= 1
                    if m >= 1 and out[m] == HAL and out[m - 1] in CONS:
                        k = m - 1
                    else:
                        break
            out[k:k] = [RA, HAL]
            i += 1
            continue
        out.extend(text([u]))
        i += 1
    return ''.join(out)

# ---------------------------------------------------------------- content streams

TOK = re.compile(rb'''\s*(?:(%[^\r\n]*)|(\((?:\\.|[^\\)])*\))|(<<|>>|\[|\])|(<[0-9A-Fa-f\s]*>)|(/[^\s/\[\]()<>{}%]*)|'''
                 rb'''([-+]?(?:\d+\.?\d*|\.\d+))|([A-Za-z'"*][A-Za-z0-9'"*]*))''', re.S)
ESC = {ord('n'): 10, ord('r'): 13, ord('t'): 9, ord('b'): 8, ord('f'): 12}


def literal(b: bytes) -> bytes:
    b, out, i = b[1:-1], bytearray(), 0
    while i < len(b):
        c = b[i]
        if c == 0x5c:
            i += 1
            c = b[i]
            if c in ESC:
                out.append(ESC[c])
            elif 0x30 <= c <= 0x37:
                j = i
                while j < i + 3 and j < len(b) and 0x30 <= b[j] <= 0x37:
                    j += 1
                out.append(int(b[i:j], 8) & 255)
                i = j
                continue
            elif c not in (10, 13):
                out.append(c)
        else:
            out.append(c)
        i += 1
    return bytes(out)


def tokens(s: bytes):
    pos = 0
    while True:
        m = TOK.match(s, pos)
        if not m or m.end() == pos:
            return
        pos = m.end()
        if m.group(2):
            yield 'str', literal(m.group(2))
        elif m.group(3):
            yield 'd', m.group(3)
        elif m.group(4):
            yield 'str', bytes.fromhex(re.sub(rb'\s', b'', m.group(4)[1:-1]).decode())
        elif m.group(5):
            yield 'name', m.group(5)[1:]
        elif m.group(6):
            yield 'num', float(m.group(6))
        elif m.group(7):
            if m.group(7) == b'BI':
                pos = s.find(b'EI', pos) + 2
                continue
            yield 'op', m.group(7)


class Doc:
    def __init__(self, data: bytes):
        self.o = pdf_objects(data)
        cat = next(r for r in self.o.values() if b'/Catalog' in r[:200])
        self.pages = self._pages(int(re.search(rb'/Pages\s+(\d+)\s+0\s+R', cat).group(1)))
        self.fonts: dict[int, dict] = {}

    def _pages(self, n: int) -> list[int]:
        d = self.o[n]
        if re.search(rb'/Type\s*/Pages', d):
            kids = re.search(rb'/Kids\s*\[([^\]]*)\]', d).group(1)
            return [p for k in re.findall(rb'(\d+)\s+0\s+R', kids) for p in self._pages(int(k))]
        return [n]

    def font(self, fid: int) -> dict:
        if fid not in self.fonts:
            d = self.o[fid]
            f = {'name': re.search(rb'/BaseFont\s*/([^\s/]+)', d).group(1).decode(), 'type0': b'/Type0' in d}
            if f['type0']:
                desc = int(re.search(rb'/DescendantFonts\s*\[?\s*(\d+)', d).group(1))
                if b'/FontDescriptor' not in self.o[desc]:
                    desc = int(re.search(rb'(\d+)\s+0\s+R', self.o[desc]).group(1))
                fd = ref(self.o[desc], rb'FontDescriptor')
                f['font'] = Font(stream(self.o[ref(self.o[fd], rb'FontFile2')])[1])
            self.fonts[fid] = f
        return self.fonts[fid]

    def runs(self, page: int) -> list:
        """(x, y, size, font id, bytes) of every text-showing operator outside /Artifact marked content."""
        d = self.o[page]
        m = re.search(rb'/Font\s*<<(.*?)>>', d, re.S)
        fonts = {k: int(v) for k, v in re.findall(rb'/(\w+)\s+(\d+)\s+0\s+R', m.group(1))}
        m = re.search(rb'/Contents\s*\[([^\]]*)\]', d)
        ids = [int(x) for x in re.findall(rb'(\d+)\s+0\s+R', m.group(1))] if m else [ref(d, rb'Contents')]
        s = b'\n'.join(stream(self.o[i])[1] for i in ids)
        out, ops, mc, gs = [], [], [], []
        font, size, tm, lm, tl = None, 0.0, [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0], 0.0
        for k, v in tokens(s):
            if k != 'op':
                ops.append((k, v))
                continue
            args, ops = ops, []
            nums = [a[1] for a in args if a[0] == 'num']
            if v in (b'BDC', b'BMC'):
                mc.append(next((a[1] for a in args if a[0] == 'name'), b''))
            elif v == b'EMC':
                mc and mc.pop()
            elif v == b'q':
                gs.append((font, size))
            elif v == b'Q':
                if gs:
                    font, size = gs.pop()
            elif v == b'BT':
                tm, lm = [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0]
            elif v == b'Tf':
                font, size = fonts.get(next(a[1] for a in args if a[0] == 'name')), nums[-1]
            elif v == b'Tm':
                tm, lm = nums[-6:], nums[-6:]
            elif v in (b'Td', b'TD'):
                tx, ty = nums[-2:]
                lm = lm[:4] + [lm[4] + tx * lm[0] + ty * lm[2], lm[5] + tx * lm[1] + ty * lm[3]]
                tm = list(lm)
                if v == b'TD':
                    tl = -ty
            elif v == b'TL':
                tl = nums[-1]
            elif v in (b'T*', b"'", b'"'):
                lm = lm[:4] + [lm[4] - tl * lm[2], lm[5] - tl * lm[3]]
                tm = list(lm)
            if v in (b'Tj', b'TJ', b"'", b'"') and b'Artifact' not in mc:
                codes = b''.join(a[1] for a in args if a[0] == 'str')
                if codes:
                    out.append((tm[4], tm[5], size, font, codes))
        return out

    def lines(self, page: int) -> list[dict]:
        """The page's lines (a new line where the baseline moves by more than 5pt), each as visual-order units."""
        lines, cur = [], None
        for x, y, size, fid, codes in self.runs(page):
            f = self.font(fid)
            if cur is None or abs(y - cur['y']) > 5:
                cur = {'x': x, 'y': y, 'units': []}
                lines.append(cur)
            if f['type0']:
                for k in range(0, len(codes) - 1, 2):
                    cur['units'] += f['font'].units(codes[k] * 256 + codes[k + 1])
                continue
            for c in codes.decode('cp1252'):
                if not f['name'].endswith('Preeti') or c in ' ,':
                    cur['units'].append(c)
                elif c == 'm':   # Preeti's hook that turns the preceding प into फ
                    k = next(k for k in range(len(cur['units']) - 1, -1, -1) if cur['units'][k] == 'प')
                    assert k >= len(cur['units']) - 3, 'Preeti m too far from its pa'
                    cur['units'][k] = 'फ'
                elif c in PREETI:
                    cur['units'].append(PREETI[c])
                else:
                    raise ValueError(f'unmapped Preeti character {c!r} on page {self.pages.index(page) + 1}')
        return lines


PREETI = {'\xa5': RA + HAL + ZWJ, '\xab': 'RAKAR', '(': '९'}

# ---------------------------------------------------------------- the text and its files

def source_lines(doc: Doc) -> list[dict]:
    out = []
    for n, page in enumerate(doc.pages, 1):
        for line in doc.lines(page):
            t = logical(line['units'])
            if not t.strip() or '' <= t.strip()[0] <= '':
                continue   # empty, or an amendment marker (a symbol-font glyph) or the footnote it begins
            out.append({'page': n, 'x': line['x'], 'text': t})
    return out


def num(s: str) -> int:
    return int(''.join(str(DIG.index(c)) for c in s))


def split(src: list[dict]) -> tuple[list, list, list]:
    """(preamble lines, [(article number, lines)], schedule lines). Articles start at the left margin with their own
    number, in order; part headings (भाग–N and its title) are dropped."""
    i = next(k for k, l in enumerate(src) if l['text'].strip() == 'प्रस्तावना')
    pre, arts, sch, mode = [], [], [], 'pre'
    for l in src[i:]:
        t = l['text'].strip()
        if re.fullmatch('भाग[–-][%s]+' % DIG, t):
            mode = 'part'
            continue
        if re.fullmatch('अनुसूची[–-][%s]+' % DIG, t) and mode != 'pre':
            mode = 'sch'
        m = re.match('([%s]+)\\s*\\.?' % DIG, t)
        if mode != 'sch' and m and l['x'] < 80 and num(m.group(1)) == len(arts) + 1:
            arts.append((m.group(1), [l]))
            mode = 'art'
        elif mode == 'pre':
            pre.append(l)
        elif mode == 'art':
            arts[-1][1].append(l)
        elif mode == 'sch':
            sch.append(l)
    return pre, arts, sch


MARK = re.compile('(\\((?:[%s]+[क-ह]?|[क-ह]्?[क-ह]?)\\)|तर |स्पष्टीकरण)' % DIG)


def clean(s: str) -> str:
    return re.sub(' +', ' ', s).strip()


def article(n: str, ls: list[dict]) -> str:
    first = clean(ls[0]['text'])
    first = first[re.match('[%s]+\\s*\\.?\\s*' % DIG, first).end():]
    paras: list[str] = []
    for t in [first] + [clean(l['text']) for l in ls[1:]]:
        if not t:
            continue
        if paras and not MARK.match(t):
            paras[-1] += ' ' + t
        else:
            paras.append(t)
    head = paras[0]
    i = head.find('ः')   # the heading ends at its colon (visarga)
    title, rest = (head[:i].strip(), head[i + 1:].lstrip(' –').strip()) if i >= 0 else ('', head)
    return '\n'.join(['# धारा %s. %s' % (n, title)] + ([rest] if rest else []) + paras[1:]) + '\n'


def build(pdf: bytes) -> dict[str, str]:
    pre, arts, sch = split(source_lines(Doc(pdf)))
    if [num(a[0]) for a in arts] != list(range(1, 309)):
        raise SystemExit(f'expected धारा १-३०८, found {len(arts)} articles')
    files = {'preamble.md': ' '.join(clean(l['text']) for l in pre if clean(l['text'])) + '\n'}
    for n, ls in arts:
        files['art-%03d.md' % num(n)] = article(n, ls)
    files['schedules.md'] = '\n'.join(clean(l['text']) for l in sch if clean(l['text'])) + '\n'
    if len(re.findall('^अनुसूची[–-]', files['schedules.md'], re.M)) != 9:
        raise SystemExit('expected nine schedules')
    return files


README = f"""# नेपालको संविधान: Nepali text

The Constitution of Nepal (नेपालको संविधान), promulgated 2072-06-03 (20 September 2015), as amended by नेपालको संविधान
(पहिलो संशोधन), २०७२ (authenticated 2072-11-16, 28 February 2016) and {AMENDMENT} (authenticated 2077-03-04,
18 June 2020). No later amendment had been made by {RETRIEVED}.

- Files: `preamble.md`, `art-001.md` to `art-308.md` (धारा १ to ३०८), `schedules.md` (अनुसूची १ to ९).
- Source: the Nepal Law Commission's official consolidated Nepali text, {PAGE}
  (PDF: {PDF}), retrieved {RETRIEVED}.
- sha256 of the PDF: `{SHA256}`
- Rebuilt by `tools/constitution/append.py`, which reads the PDF's glyphs through its embedded fonts (no OCR).
- The English translation is in `constitution/constitution/`.
"""


def message(files: dict) -> str:
    return f"""Correction: नेपालको संविधान restored in {FOLDER}/, as amended by {AMENDMENT}

On 2026-11-16 the commit of भूमि सम्बन्धी केही नेपाल ऐन संशोधन गर्ने अध्यादेश, २०८३ ({SUPERSEDES[:7]}) was written into {FOLDER}/, the folder of नेपालको संविधान: it replaced धारा १-६ and the preamble with that ordinance's sections and removed धारा ७-३०८ and the schedules. The Constitution was not amended. This commit puts its current text back: the preamble, धारा १-३०८ and the nine schedules, as amended by the First Amendment (२०७२) and the Second Amendment (२०७७), from the Law Commission's consolidated Nepali text.

The words are those published here on 2020-06-18 (227306d), read again from the same PDF; in धारा ९६ and १४३ the heading now stands in the heading line. The ordinance's text stays in history at {SUPERSEDES[:7]}. Also adds {FOLDER}/README.md and tools/constitution/append.py, which rebuilds these files.

Kind: constitution
Kind: correction
Law: {AMENDMENT}
Act: नेपालको संविधान
Act-id: {ACT_ID}
Language: ne
In-force: {IN_FORCE}
In-force-basis: authentication of {AMENDMENT} (B.S. 2077-3-4), the latest amendment the Commission's cover lists
Corrects: {ACT_ID} {WRONG_FROM}..
Supersedes: {SUPERSEDES}
Reason: the ordinance's commit carried this act's id and folder; the Constitution's text is unchanged since the Second Amendment
Act-path: {FOLDER}
Provisions: {len(files)}
Source: {PAGE}
Consolidated: {PDF}
Source-sha256: {SHA256}
Text-source: publisher PDF text layer, read by glyph id (embedded Kalimati cmap + GSUB); no OCR
"""


def git(repo: Path, *args: str, env: dict | None = None) -> str:
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, encoding='utf-8',
                          check=True, env=env).stdout


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--repo', default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument('--pdf', help='a local copy of the PDF (else it is downloaded)')
    ap.add_argument('--dry-run', action='store_true', help='write the files, do not commit')
    a = ap.parse_args()
    if a.pdf:
        pdf = Path(a.pdf).read_bytes()
    else:
        req = urllib.request.Request(PDF, headers={'User-Agent': 'Mozilla/5.0 (compatible; law-archive)'})
        pdf = urllib.request.urlopen(req, timeout=120).read()
    if hashlib.sha256(pdf).hexdigest() != SHA256:
        raise SystemExit('the PDF differs from the one this script was written for (sha256 mismatch)')
    files = build(pdf)
    repo = Path(a.repo)
    folder = repo / FOLDER
    folder.mkdir(exist_ok=True)
    for p in folder.glob('*.md'):
        p.unlink()
    for name, body in files.items():
        (folder / name).write_bytes(body.encode('utf-8'))
    (folder / 'README.md').write_bytes(README.encode('utf-8'))
    print(f'{len(files)} files written to {folder}')
    if a.dry_run:
        return
    git(repo, 'add', '-A', '--', FOLDER, 'tools/constitution')
    env = dict(os.environ, GIT_AUTHOR_NAME=AMENDMENT, GIT_AUTHOR_EMAIL=AUTHOR_EMAIL,
               GIT_AUTHOR_DATE=f'{IN_FORCE}T12:00:00+05:45',
               GIT_COMMITTER_DATE=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+00:00'))
    last = int(git(repo, 'log', '-1', '--format=%ct').strip())
    if dt.datetime.now(dt.timezone.utc).timestamp() < last:
        raise SystemExit('main has a committer date in the future; committer dates must not go backwards')
    msg = repo / '.git' / 'CONSTITUTION_MSG'
    msg.write_bytes(message(files).encode('utf-8'))
    git(repo, '-c', 'user.name=Lexifina', '-c', 'user.email=nepal-law@lexifina.com', '-c', 'core.autocrlf=false',
        'commit', '-q', '-F', str(msg), env=env)
    msg.unlink()
    print(git(repo, 'log', '-1', '--format=%H %an'))


if __name__ == '__main__':
    sys.exit(main())
