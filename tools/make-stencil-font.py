"""Makes QR Stencil, the page's Bold stencil caption font, from Archivo Black.

A stencil needs a bridge wherever a letter encloses a counter (the middle of an O, A or e), or that middle falls out
when the letter is cut from a sheet. This script cuts one gap per counter, and nowhere else, so letters like C and S
stay whole. Each gap goes through the thinnest stroke between the middle of the counter and the outside of the letter,
preferring a vertical slit across a horizontal stroke, centered, on top.

The font is trimmed to Latin letters, its hinting is dropped (the new outlines would break it), and it is renamed
QR Stencil, as the SIL Open Font License asks of modified versions. Archivo Black is by Omnibus-Type, under that license:
https://github.com/google/fonts/tree/main/ofl/archivoblack

Needs Python 3 with fonttools and skia-pathops (pip install fonttools skia-pathops).
Usage: python make-stencil-font.py ArchivoBlack-Regular.ttf QRStencil.ttf [gap width as a share of the em, default 0.09]

To use the new font, replace the base64 text inside <script type="text/plain" id="stencil-font"> at the end of
index.html with the new file's base64, in lines of 120 characters.
"""
import math
import sys

import pathops
from fontTools import subset
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.stdout.reconfigure(encoding="utf-8")
src, out = sys.argv[1], sys.argv[2]
GAP_EM = float(sys.argv[3]) if len(sys.argv) > 3 else 0.09

# Google Fonts' "latin" subset: what a caption is likely to use
LATIN = list(range(0x20, 0x7F)) + list(range(0xA0, 0x100)) + [0x131, 0x152, 0x153, 0x2BB, 0x2BC, 0x2C6, 0x2DA, 0x2DC,
         0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200A, 0x2010, 0x2011, 0x2012,
         0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026, 0x2030, 0x2039, 0x203A, 0x2044,
         0x2074, 0x20AC, 0x2122, 0x2191, 0x2193, 0x2212, 0x2215, 0xFEFF, 0xFFFD]

# 1. Trim the font first, so only the glyphs that stay get worked on
font = TTFont(src)
source_version = font["name"].getDebugName(5) or ""
opts = subset.Options()
opts.hinting = False
opts.desubroutinize = True
opts.glyph_names = False
opts.name_IDs = ["*"]
opts.name_languages = ["*"]
opts.layout_features = ["*"]
opts.notdef_outline = True
trim = subset.Subsetter(opts)
trim.populate(unicodes=LATIN)
trim.subset(font)

upm = font["head"].unitsPerEm
GAP = GAP_EM * upm
glyf, hmtx = font["glyf"], font["hmtx"]
gset = font.getGlyphSet()


def to_path(name):
    p = pathops.Path()
    gset[name].draw(p.getPen(glyphSet=gset))
    p.simplify(fix_winding=True)
    return p


def flatten(path, steps=12):
    """the closed polygons of a path's contours"""
    rec = RecordingPen()
    path.draw(rec)
    mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    polys, cur = [], []
    for op, args in rec.value:
        if op == "moveTo":
            cur = [args[0]]
        elif op == "lineTo":
            cur.append(args[0])
        elif op == "qCurveTo":
            pts, segs = list(args), []
            if pts[-1] is None:
                # a closed curve of control points only: its on-curve points are the midpoints between them
                offs = pts[:-1]
                p0 = mid(offs[-1], offs[0])
                cur = [p0]
                for i, c in enumerate(offs):
                    segs.append((c, mid(c, offs[(i + 1) % len(offs)])))
            else:
                # on-curve points are implied between consecutive control points
                p0, offs, end = cur[-1], pts[:-1], pts[-1]
                for i, c in enumerate(offs):
                    segs.append((c, end if i == len(offs) - 1 else mid(c, offs[i + 1])))
            for c, e in segs:
                for k in range(1, steps + 1):
                    t = k / steps
                    cur.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * e[0],
                                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * e[1]))
                p0 = e
        elif op == "curveTo":
            (c1, c2, e), p0 = args, cur[-1]
            for k in range(1, steps + 1):
                t = k / steps
                mt = 1 - t
                cur.append((mt ** 3 * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t ** 3 * e[0],
                            mt ** 3 * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t ** 3 * e[1]))
        elif op in ("closePath", "endPath"):
            if len(cur) > 2:
                polys.append(cur)
            cur = []
    return polys


def area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2


def inside(pt, poly):
    x, y, hit = pt[0], pt[1], False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def counters_of(polys):
    """contours inside an odd number of others enclose light: the counters"""
    return [p for i, p in enumerate(polys) if sum(1 for j, q in enumerate(polys) if j != i and inside(p[0], q)) % 2 == 1]


def crossings(polys, axis, at):
    """where the line x = at (axis 0) or y = at (axis 1) crosses the outlines, in order along it"""
    o, hits = 1 - axis, []
    for poly in polys:
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            if (a[axis] > at) != (b[axis] > at):
                hits.append(a[o] + (at - a[axis]) * (b[o] - a[o]) / (b[axis] - a[axis]))
    return sorted(hits)


def way_out(polys, counters, counter, axis, at, direction):
    """Along one line, from inside the counter in one direction: the stroke crossed to reach the outside of the letter,
    as (counter side, outside side, free space past it, room inside the counter), or None if the line leads elsewhere."""
    hits = crossings(polys, axis, at)
    # ink runs from hits[0] to hits[1], hits[2] to hits[3] and so on; light is in between
    for k in range(1, len(hits) - 1, 2):
        lo, hi = hits[k], hits[k + 1]
        if not inside((at, (lo + hi) / 2) if axis == 0 else ((lo + hi) / 2, at), counter):
            continue
        if direction > 0:
            if k + 2 >= len(hits):
                return None
            start, end = hi, hits[k + 2]
            beyond = hits[k + 3] - end if k + 3 < len(hits) else math.inf
            probe = end + min(beyond, 4) / 2
        else:
            if k < 1:
                return None
            start, end = lo, hits[k - 1]
            beyond = end - hits[k - 2] if k >= 2 else math.inf
            probe = end - min(beyond, 4) / 2
        # past the stroke has to be the outside of the letter, not another counter
        if any(inside((at, probe) if axis == 0 else (probe, at), c) for c in counters):
            return None
        return start, end, beyond, hi - lo
    return None


def best_gap(polys, counters, counter):
    # across the middle of the counter first, so bowls read like an O with a slit; further out only if the middle has
    # no way out
    for middle in (0.05, 0.2, 0.5):
        best = None
        xs, ys = [p[0] for p in counter], [p[1] for p in counter]
        for axis in (0, 1):
            lo, hi = (min(xs), max(xs)) if axis == 0 else (min(ys), max(ys))
            span, centre = hi - lo, (lo + hi) / 2
            gw = min(GAP, span / 1.6)   # small counters (the ring of Å, the R in ®) get a narrower gap
            if gw < upm * 0.02:
                continue
            for i in range(41):
                c = lo + gw / 2 + (span - gw) * i / 40
                if abs(c - centre) > span * middle:
                    continue
                for direction in (1, -1):
                    runs = [way_out(polys, counters, counter, axis, c + d, direction) for d in (-gw / 2, 0, gw / 2)]
                    if any(r is None for r in runs):
                        continue
                    thick = max(abs(r[1] - r[0]) for r in runs)
                    # the cut runs a little past both sides of the stroke, but never into other ink
                    far = max(r[1] for r in runs) if direction > 0 else min(r[1] for r in runs)
                    near = min(r[0] for r in runs) if direction > 0 else max(r[0] for r in runs)
                    spare_out = min(r[2] - abs(far - r[1]) for r in runs)
                    spare_in = min(r[3] - abs(near - r[0]) for r in runs)
                    if spare_out <= 2 or spare_in <= 2:
                        continue
                    # the thinnest stroke; then vertical slits across horizontal strokes, centered, on top
                    score = thick * (1 if axis == 0 else 1.15) + abs(c - centre) / max(span, 1) * thick * 0.25 + (0 if direction > 0 else thick * 0.08)
                    if best is None or score < best[0]:
                        a = near - direction * min(spare_in / 2, upm * 0.02)
                        b = far + direction * min(spare_out / 2, upm * 0.02)
                        best = (score, axis, c, min(a, b), max(a, b), thick, gw)
        if best:
            return best
    return None


def slot(axis, c, a, b, gw):
    r = pathops.Path()
    pen = r.getPen()
    x0, x1, y0, y1 = (c - gw / 2, c + gw / 2, a, b) if axis == 0 else (a, b, c - gw / 2, c + gw / 2)
    pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
    return r


# 2. Cut a gap out of each counter, one counter at a time, until none is left. Composite glyphs (accented letters
# built from parts) take the gaps of their parts.
report = {}
for name in font.getGlyphOrder():
    g = glyf[name]
    if name == ".notdef" or g.isComposite() or g.numberOfContours <= 0:
        continue
    path = to_path(name)
    if not counters_of(flatten(path)):
        continue
    cuts = []
    for _ in range(8):
        polys = flatten(path)
        counters = counters_of(polys)
        if not counters:
            break
        counter = max(counters, key=lambda h: abs(area(h)))
        gap = best_gap(polys, counters, counter)
        if gap is None:
            cuts.append("no way out found")
            break
        _, axis, c, a, b, thick, gw = gap
        path = pathops.op(path, slot(axis, c, a, b, gw), pathops.PathOp.DIFFERENCE)
        path.simplify(fix_winding=True)
        cuts.append(("vertical" if axis == 0 else "horizontal") + f" at {round(c)}, through {round(thick)} units" + (f", {round(gw)} wide" if gw < GAP else ""))
    pen = TTGlyphPen(None)
    path.draw(pen)
    new = pen.glyph()
    new.recalcBounds(glyf)
    glyf[name] = new
    hmtx[name] = (hmtx[name][0], new.xMin if new.numberOfContours > 0 else 0)
    report[name] = cuts

gset = font.getGlyphSet()
left = [n for n in font.getGlyphOrder() if n != ".notdef" and counters_of(flatten(to_path(n)))]

# 3. A name of its own, with the original copyright and license kept
nm = font["name"]
for rec in list(nm.names):
    if rec.nameID in (1, 3, 4, 5, 6, 16, 17, 21, 22):
        nm.removeNames(nameID=rec.nameID)
for nid, text in ((1, "QR Stencil"), (2, "Regular"), (4, "QR Stencil"), (5, "Version 1.000"), (6, "QRStencil-Regular")):
    nm.setName(text, nid, 3, 1, 0x409)
    nm.setName(text, nid, 1, 0, 0)
nm.setName(f"QR Stencil 1.000; from Archivo Black {source_version}".strip(), 3, 3, 1, 0x409)
nm.setName("Archivo Black with a bridge cut only where a letter encloses a counter, for laser-cut QR code captions. "
           "Modified from Archivo Black by Omnibus-Type.", 10, 3, 1, 0x409)
font["head"].fontRevision = 1.0
font.save(out)

cmap, chars = font.getBestCmap(), {}
for u, gname in cmap.items():
    chars.setdefault(gname, []).append(chr(u))
print(f"{len(font.getGlyphOrder())} glyphs, {upm} units per em, gaps {round(GAP)} units wide")
for name, cuts in report.items():
    print(f"  {name} {''.join(chars.get(name, []))}: " + "; ".join(cuts))
print("still enclosed:", ", ".join(left) or "nothing")
