"""Makes QR Stencil, the page's Bold stencil caption font, from Archivo Black.

A stencil needs a bridge wherever a letter encloses a counter (the middle of an O, A or e), or that middle falls out
when the letter is cut from a sheet. This script opens each counter with one gap that follows how the letter is built,
and leaves every other letter whole, so C and S get no gaps:
  - a bowl comes away from its stem along the stem's inner edge, the whole way: B D P R Þ Ð, b p þ, a d q ª
  - the crossbar of an A (and of the A in Æ) comes away from the right leg, along the leg
  - the crossbar of an e comes away from the right side of its bowl
  - round counters with no stem to follow (O Q 0 o 6 8 9 g and others) get a slit across the middle

The font is trimmed to Latin letters, its hinting is dropped (the new outlines would break it), and it is renamed
QR Stencil, as the SIL Open Font License asks of modified versions. Archivo Black is by Omnibus-Type, under that license:
https://github.com/google/fonts/tree/main/ofl/archivoblack

Needs Python 3 with fonttools and skia-pathops (pip install fonttools skia-pathops).
Usage: python make-stencil-font.py ArchivoBlack-Regular.ttf QRStencil.ttf [gap width as a share of the em, default 0.06]

To use the new font, replace the base64 text inside <script type="text/plain" id="stencil-font"> at the end of
index.html with the new file's base64, in lines of 120 characters.
"""
import math
import sys
import unicodedata

import pathops
from fontTools import subset
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.stdout.reconfigure(encoding="utf-8")
src, out = sys.argv[1], sys.argv[2]
GAP_EM = float(sys.argv[3]) if len(sys.argv) > 3 else 0.06

# How each letter opens, by the letter it's built on (accented letters follow theirs): the side of the counter whose
# straight edge the gap runs along, and which way the gap runs from the counter to get out of the letter.
SEAMS = {
    "A": ("leg", "down"), "Æ": ("leg", "down"),
    "B": ("left", "both"), "D": ("left", "both"), "Ð": ("left", "both"), "P": ("left", "both"), "R": ("left", "both"),
    "Þ": ("left", "both"), "b": ("left", "both"), "p": ("left", "both"), "þ": ("left", "both"),
    "a": ("right", "both"), "d": ("right", "both"), "q": ("right", "both"), "ª": ("right", "both"),
    "e": ("eye", "down"),
}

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
TRAP = 0.05 * upm   # how far from a gap the stem's edge is straightened
glyf, hmtx = font["glyf"], font["hmtx"]
gset = font.getGlyphSet()


def to_path(name):
    p = pathops.Path()
    gset[name].draw(p.getPen(glyphSet=gset))
    p.simplify(fix_winding=True)
    return p


def contours_of(path, steps=12):
    """each contour of a path: its polygon, and its straight stretches as (start, end) pairs"""
    rec = RecordingPen()
    path.draw(rec)
    mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    def straight(p0, c, e):
        dx, dy = e[0] - p0[0], e[1] - p0[1]
        return abs((c[0] - p0[0]) * dy - (c[1] - p0[1]) * dx) / (math.hypot(dx, dy) or 1) < 0.5

    out, poly, lines = [], [], []
    for op, args in rec.value:
        if op == "moveTo":
            poly, lines = [args[0]], []
        elif op == "lineTo":
            lines.append((poly[-1], args[0]))
            poly.append(args[0])
        elif op == "qCurveTo":
            pts, segs = list(args), []
            if pts[-1] is None:
                # a closed curve of control points only: its on-curve points are the midpoints between them
                offs = pts[:-1]
                p0 = mid(offs[-1], offs[0])
                poly, lines = [p0], []
                for i, c in enumerate(offs):
                    segs.append((c, mid(c, offs[(i + 1) % len(offs)])))
            else:
                # on-curve points are implied between consecutive control points
                p0, offs, end = poly[-1], pts[:-1], pts[-1]
                for i, c in enumerate(offs):
                    segs.append((c, end if i == len(offs) - 1 else mid(c, offs[i + 1])))
            for c, e in segs:
                if straight(p0, c, e):
                    lines.append((p0, e))
                    poly.append(e)
                else:
                    for k in range(1, steps + 1):
                        t = k / steps
                        poly.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * e[0],
                                     (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * e[1]))
                p0 = e
        elif op in ("closePath", "endPath"):
            if len(poly) > 2:
                if poly[0] != poly[-1]:
                    lines.append((poly[-1], poly[0]))
                out.append({"poly": poly, "lines": lines})
            poly, lines = [], []
    return out


def area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2


def inside(pt, poly):
    x, y, hit = pt[0], pt[1], False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def counters_of(contours):
    """contours inside an odd number of others enclose light: the counters"""
    return [c for i, c in enumerate(contours) if sum(1 for j, o in enumerate(contours) if j != i and inside(c["poly"][0], o["poly"])) % 2 == 1]


def hits_along(contours, q0, d):
    """where the line q0 + t·d crosses the outlines, as values of t in order"""
    ts = []
    for c in contours:
        poly = c["poly"]
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            ex, ey = b[0] - a[0], b[1] - a[1]
            den = d[0] * ey - d[1] * ex
            if abs(den) < 1e-12:
                continue
            wx, wy = a[0] - q0[0], a[1] - q0[1]
            t = (wx * ey - wy * ex) / den
            s = (wx * d[1] - wy * d[0]) / den
            if 0 <= s < 1:
                ts.append(t)
    return sorted(ts)


def way_out(contours, counters, q0, d, sign):
    """From inside a counter along q0 + t·d, one way (sign): where the line leaves the last stroke it crosses and comes out
    into the open (not into another counter), and where the next stroke beyond starts, if any."""
    ahead = sorted((t for t in hits_along(contours, q0, d) if t * sign > 1e-6), key=lambda t: t * sign)
    for i in range(1, len(ahead), 2):
        leave = ahead[i]
        nxt = ahead[i + 1] if i + 1 < len(ahead) else None
        step = min(2.0, abs(nxt - leave) / 2) if nxt is not None else 2.0
        probe = (q0[0] + (leave + sign * step) * d[0], q0[1] + (leave + sign * step) * d[1])
        if not any(inside(probe, c["poly"]) for c in counters):
            return leave, nxt
    return None


def strip(p0, d, n, t0, t1, gw):
    """the band from p0 + t0·d to p0 + t1·d, gw wide toward n"""
    r = pathops.Path()
    pen = r.getPen()
    a = (p0[0] + t0 * d[0], p0[1] + t0 * d[1])
    b = (p0[0] + t1 * d[0], p0[1] + t1 * d[1])
    pen.moveTo(a); pen.lineTo(b); pen.lineTo((b[0] + gw * n[0], b[1] + gw * n[1])); pen.lineTo((a[0] + gw * n[0], a[1] + gw * n[1]))
    pen.closePath()
    return r


def seam_gap(contours, counters, counter, side, direction):
    """A gap along the counter's straight edge on one side (the inner edge of a stem or leg), on the counter's side of
    that edge, running on through every stroke that joins there until it comes out into the open. The stroke beyond
    the edge keeps its full width."""
    xs, ys = [p[0] for p in counter["poly"]], [p[1] for p in counter["poly"]]
    cx, h = (min(xs) + max(xs)) / 2, max(ys) - min(ys)
    best = None
    for a, b in counter["lines"]:
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        # lowercase bowls touch their stem only briefly, between the curves where they join it
        if length < max(upm * 0.02, 0.1 * h) or dy == 0:
            continue
        mx = (a[0] + b[0]) / 2
        if side in ("left", "right"):
            if abs(dx) > 0.05 * abs(dy) or (mx > cx if side == "left" else mx < cx):
                continue
            key = (round(mx) if side == "left" else -round(mx), -length)
        elif side == "leg":
            if not 0.15 * abs(dy) < abs(dx) < 3 * abs(dy) or mx < cx:
                continue
            key = (-length,)
        else:
            continue
        if best is None or key < best[0]:
            best = (key, a, b)
    if best is None:
        return None
    _, a, b = best
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    if d[1] < 0:
        d = (-d[0], -d[1])
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    n = (-d[1], d[0])
    if not inside((m[0] + 2 * n[0], m[1] + 2 * n[1]), counter["poly"]):
        n = (d[1], -d[0])
    ends = {}
    for sign in ((1, -1) if direction == "both" else (-1,)):
        leaves, limits = [], []
        for o in (0.5, GAP / 2, GAP - 0.5):
            q0 = (m[0] + o * n[0], m[1] + o * n[1])
            r = way_out(contours, counters, q0, d, sign)
            if r is None:
                return None
            leaves.append(r[0])
            if r[1] is not None:
                limits.append(r[1])
        far = max(leaves, key=lambda t: t * sign) + sign * upm * 0.02
        if limits:
            # never on into the next stroke out there
            near_limit = min(limits, key=lambda t: t * sign)
            if (far - near_limit) * sign >= 0:
                far = max(leaves, key=lambda t: t * sign) + sign * min(upm * 0.02, abs(near_limit - max(leaves, key=lambda t: t * sign)) / 2)
        ends[sign] = far
    t_up, t_down = ends.get(1, 0.0), ends.get(-1, 0.0)
    # The stem keeps a clean, straight edge along the gap: the small notches the font has where strokes join (ink
    # traps) are filled in on the stem's side, as far along as the stem itself goes.
    fill = None
    q_stem = (m[0] - TRAP * n[0], m[1] - TRAP * n[1])
    if any(inside(q_stem, c["poly"]) for c in contours) and not any(inside(q_stem, c["poly"]) for c in counters):
        ts = hits_along(contours, q_stem, d)
        above, below = [t for t in ts if t > 0], [t for t in ts if t < 0]
        if above and below:
            lo, hi = max(t_down, max(below)), min(t_up, min(above))
            if hi > lo:
                fill = strip((m[0] - TRAP * n[0], m[1] - TRAP * n[1]), d, n, lo, hi, TRAP)
    return strip(m, d, n, t_down, t_up, GAP), fill, f"{side} seam along ({round(a[0])},{round(a[1])})-({round(b[0])},{round(b[1])})"


def slit_gap(contours, counters, counter, right_end=False):
    """A slit across the middle of the counter, through the thinnest stroke out to the open, preferring a vertical slit
    on top. With right_end, a vertical slit downward at the counter's right end (the crossbar of an e)."""
    polys_counters = [c["poly"] for c in counters]
    xs, ys = [p[0] for p in counter["poly"]], [p[1] for p in counter["poly"]]
    for middle in ((0.05, 0.2, 0.5) if not right_end else (0.5,)):
        best = None
        for axis in ((0, 1) if not right_end else (0,)):
            lo, hi = (min(xs), max(xs)) if axis == 0 else (min(ys), max(ys))
            span, centre = hi - lo, (lo + hi) / 2
            gw = min(GAP, span / 1.6)   # small counters (the ring of Å, the R in ®) get a narrower gap
            if gw < upm * 0.02:
                continue
            d = (0.0, 1.0) if axis == 0 else (1.0, 0.0)
            for i in range(41):
                c = lo + gw / 2 + (span - gw) * i / 40
                if abs(c - centre) > span * middle:
                    continue
                for sign in ((1, -1) if not right_end else (-1,)):
                    runs = []
                    for off in (-gw / 2, 0, gw / 2):
                        at = c + off
                        # start inside the counter on this line
                        q_line = (at, 0.0) if axis == 0 else (0.0, at)
                        ts = hits_along(contours, q_line, d)
                        start = None
                        for k in range(len(ts) - 1):
                            mid_t = (ts[k] + ts[k + 1]) / 2
                            pt = (at, mid_t) if axis == 0 else (mid_t, at)
                            if inside(pt, counter["poly"]):
                                start = (ts[k], ts[k + 1])
                                break
                        if start is None:
                            runs = None
                            break
                        mid_t = (start[0] + start[1]) / 2
                        q0 = (at, mid_t) if axis == 0 else (mid_t, at)
                        r = way_out(contours, counters, q0, d, sign)
                        if r is None:
                            runs = None
                            break
                        edge = (start[1] if sign > 0 else start[0]) - mid_t
                        runs.append((mid_t, edge, r[0], r[1]))
                    if not runs:
                        continue
                    thick = max(abs(r[2] - r[1]) for r in runs)
                    far = max((r[0] + r[2] for r in runs), key=lambda t: t * sign)
                    limits = [r[0] + r[3] for r in runs if r[3] is not None]
                    if limits and (far + sign * 2 - min(limits, key=lambda t: t * sign)) * sign >= 0:
                        continue
                    near = min((r[0] + r[1] for r in runs), key=lambda t: t * sign)
                    if right_end:
                        score = -c
                    else:
                        score = thick * (1 if axis == 0 else 1.15) + abs(c - centre) / max(span, 1) * thick * 0.25 + (0 if sign > 0 else thick * 0.08)
                    if best is None or score < best[0]:
                        pad = upm * 0.02
                        out_end = far + sign * pad
                        if limits:
                            out_end = far + sign * min(pad, abs(min(limits, key=lambda t: t * sign) - far) / 2)
                        best = (score, axis, c, near - sign * pad, out_end, gw, thick)
        if best:
            _, axis, c, a, b, gw, thick = best
            lo_t, hi_t = min(a, b), max(a, b)
            if axis == 0:
                p0, d, n = (c - gw / 2, 0.0), (0.0, 1.0), (1.0, 0.0)
            else:
                p0, d, n = (0.0, c - gw / 2), (1.0, 0.0), (0.0, 1.0)
            return strip(p0, d, n, lo_t, hi_t, gw), None, ("vertical" if axis == 0 else "horizontal") + f" slit at {round(c)}, through {round(thick)}" + (f", {round(gw)} wide" if gw < GAP else "")
    return None


def base_letter(name, chars):
    for ch in chars.get(name, []):
        base = unicodedata.normalize("NFD", ch)[0]
        if base in SEAMS:
            return base
    return None


# 2. Open each counter, one at a time, until none is left. Composite glyphs (accented letters built from parts) take
# the gaps of their parts.
cmap, chars = font.getBestCmap(), {}
for u, gname in cmap.items():
    chars.setdefault(gname, []).append(chr(u))
report = {}
for name in font.getGlyphOrder():
    g = glyf[name]
    if name == ".notdef" or g.isComposite() or g.numberOfContours <= 0:
        continue
    path = to_path(name)
    if not counters_of(contours_of(path)):
        continue
    plan = SEAMS.get(base_letter(name, chars))
    cuts = []
    for _ in range(8):
        contours = contours_of(path)
        counters = counters_of(contours)
        if not counters:
            break
        counter = max(counters, key=lambda c: abs(area(c["poly"])))
        gap = None
        if plan and plan[0] == "eye":
            gap = slit_gap(contours, counters, counter, right_end=True)
        elif plan:
            gap = seam_gap(contours, counters, counter, *plan)
        if gap is None:
            gap = slit_gap(contours, counters, counter)
        if gap is None:
            cuts.append("no way out found")
            break
        path = pathops.op(path, gap[0], pathops.PathOp.DIFFERENCE)
        if gap[1] is not None:
            path = pathops.op(path, gap[1], pathops.PathOp.UNION)
        path.simplify(fix_winding=True)
        cuts.append(gap[2])
    pen = TTGlyphPen(None)
    path.draw(pen)
    new = pen.glyph()
    new.recalcBounds(glyf)
    glyf[name] = new
    hmtx[name] = (hmtx[name][0], new.xMin if new.numberOfContours > 0 else 0)
    report[name] = cuts

gset = font.getGlyphSet()
left = [n for n in font.getGlyphOrder() if n != ".notdef" and counters_of(contours_of(to_path(n)))]

# 3. A name of its own, with the original copyright and license kept
nm = font["name"]
for rec in list(nm.names):
    if rec.nameID in (1, 3, 4, 5, 6, 16, 17, 21, 22):
        nm.removeNames(nameID=rec.nameID)
for nid, text in ((1, "QR Stencil"), (2, "Regular"), (4, "QR Stencil"), (5, "Version 1.000"), (6, "QRStencil-Regular")):
    nm.setName(text, nid, 3, 1, 0x409)
    nm.setName(text, nid, 1, 0, 0)
nm.setName(f"QR Stencil 1.000; from Archivo Black {source_version}".strip(), 3, 3, 1, 0x409)
nm.setName("Archivo Black with a gap only where a letter encloses a counter, following how the letter is built, for "
           "laser-cut QR code captions. Modified from Archivo Black by Omnibus-Type.", 10, 3, 1, 0x409)
font["head"].fontRevision = 1.0
font.save(out)

print(f"{len(font.getGlyphOrder())} glyphs, {upm} units per em, gaps {round(GAP)} units wide")
for name, cuts in report.items():
    print(f"  {name} {''.join(chars.get(name, []))}: " + "; ".join(cuts))
print("still enclosed:", ", ".join(left) or "nothing")
