"""Makes QR Stencil, the page's Bold stencil caption font, from Archivo Black.

A stencil needs a bridge wherever a letter encloses a counter (the middle of an O, A or e), or that middle falls out
when the letter is cut from a sheet. This script opens each counter with gaps that follow how the letter is built,
and leaves every other letter whole, so C and S get no gaps:
  - a bowl comes away from its stem along the stem's inner edge, the whole way: B D P R Þ Ð, b p þ, a d q g ª
  - the crossbar of an A (and of the A in Æ) comes away from the right leg, along the leg
  - the crossbar of an e comes away from the left side of its bowl, along the bowl's curve
  - O o 0 6 8 9 are cut through the middle of the counter, top and bottom
  - Q is cut through the top, and along its tail through the bottom
  - the 4 is drawn again with straight strokes of even weight: a full-height stem, and a straight diagonal and the
    crossbar standing a gap away from it, at the top and through the crossbar
  - g becomes a single-story g: the q's bowl and stem with a round hooked tail as deep as the j's
  - any other counter (in @, %, Ø and the like) gets a slit across its middle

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
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.stdout.reconfigure(encoding="utf-8")
src, out = sys.argv[1], sys.argv[2]
GAP_EM = float(sys.argv[3]) if len(sys.argv) > 3 else 0.06

# How each letter is built and opened, by the letter it's built on (accented letters follow theirs):
#   ("build", what)               reshape the letter first
#   ("seam", side, way)           a gap along the counter's straight edge on that side (left, right, or the leg of an A),
#                                 running down, or both ways, until it is out of the letter
#   ("through",) / ("up",)        a vertical gap through the middle of the counter, both ways or only up
#   ("tail",)                     a gap along the outer edge of the Q's tail, from the counter down and out
#   ("eye",)                      the e's curved gap at the left end of its crossbar
PLANS = {
    "A": [("seam", "leg", "down")], "Æ": [("seam", "leg", "down")],
    **{ch: [("seam", "left", "both")] for ch in "BDÐPRÞbpþ"},
    **{ch: [("seam", "right", "both")] for ch in "adqª"},
    "g": [("build", "single-story g"), ("seam", "right", "both")],
    "4": [("build", "stencil 4")],
    **{ch: [("through",)] for ch in "Oo0689"},
    "Q": [("up",), ("tail",)],
    "e": [("eye",)],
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


def rect(x0, y0, x1, y1):
    r = pathops.Path()
    pen = r.getPen()
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0)); pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()
    return r


def polygon(pts):
    r = pathops.Path()
    pen = r.getPen()
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return r


def mapped(path, fn):
    """a copy of a path with every point moved by fn"""
    rec = RecordingPen()
    path.draw(rec)
    r = pathops.Path()
    pen = r.getPen()
    for op, args in rec.value:
        getattr(pen, op)(*[None if a is None else fn(a) for a in args])
    r.simplify(fix_winding=True)
    return r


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


def ink_at(pt, contours):
    """whether a point is inside the letter's strokes: inside an odd number of its contours"""
    return sum(1 for c in contours if inside(pt, c["poly"])) % 2 == 1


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
    a = (p0[0] + t0 * d[0], p0[1] + t0 * d[1])
    b = (p0[0] + t1 * d[0], p0[1] + t1 * d[1])
    return polygon([a, b, (b[0] + gw * n[0], b[1] + gw * n[1]), (a[0] + gw * n[0], a[1] + gw * n[1])])


def run_band(contours, counters, m, d, n, gw, signs):
    """How far a band gw wide along m + t·d, on the n side, must run from m (inside a counter) each way in signs to come
    out into the open past the last stroke it crosses, without reaching into the next stroke: (t_down, t_up)."""
    ends = {}
    for sign in signs:
        leaves, limits = [], []
        # a few units in from the edge, since a stem's edge can sit a unit or two off the counter's edge beside it (the
        # q's does), and a line run down inside the stem would carry the gap on through everything below
        for o in (min(3.0, gw / 4), gw / 2, gw - 0.5):
            r = way_out(contours, counters, (m[0] + o * n[0], m[1] + o * n[1]), d, sign)
            if r is None:
                return None
            leaves.append(r[0])
            if r[1] is not None:
                limits.append(r[1])
        last = max(leaves, key=lambda t: t * sign)
        far = last + sign * upm * 0.02
        if limits:
            near_limit = min(limits, key=lambda t: t * sign)
            if (far - near_limit) * sign >= 0:
                far = last + sign * min(upm * 0.02, abs(near_limit - last) / 2)
        ends[sign] = far
    return ends.get(-1, 0.0), ends.get(1, 0.0)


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
    ends = run_band(contours, counters, m, d, n, GAP, (1, -1) if direction == "both" else (-1,))
    if ends is None:
        return None
    t_down, t_up = ends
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
                fill = strip(q_stem, d, n, lo, hi, TRAP)
    return strip(m, d, n, t_down, t_up, GAP), fill, f"{side} seam along ({round(a[0])},{round(a[1])})-({round(b[0])},{round(b[1])})"


def through_gap(contours, counters, counter, signs=(1, -1)):
    """A vertical gap through the middle of the counter, up and down (or only up), on through the strokes around it until
    it comes out into the open: an O splits into halves."""
    xs = [p[0] for p in counter["poly"]]
    lo, hi = min(xs), max(xs)
    cx, gw = (lo + hi) / 2, min(GAP, (hi - lo) / 1.6)
    ts = hits_along([counter], (cx, 0.0), (0.0, 1.0))
    spans = [(ts[i], ts[i + 1]) for i in range(0, len(ts) - 1, 2)]
    if not spans:
        return None
    y0, y1 = max(spans, key=lambda s: s[1] - s[0])
    m, d, n = (cx - gw / 2, (y0 + y1) / 2), (0.0, 1.0), (1.0, 0.0)
    ends = run_band(contours, counters, m, d, n, gw, signs)
    if ends is None:
        return None
    return strip(m, d, n, ends[0], ends[1], gw), None, ("through" if len(signs) == 2 else "up") + f" at x {round(cx)}"


def tail_gap(contours, counters, counter):
    """A gap that carries on the line of the Q's tail: along the tail's outer edge, from the counter down through the
    bowl and out beside the tail."""
    bottom = min(p[1] for p in counter["poly"])
    best = None
    for c in contours:
        if c in counters:
            continue
        for a, b in c["lines"]:
            dx, dy = b[0] - a[0], b[1] - a[1]
            if math.hypot(dx, dy) < 0.1 * upm or not 0.4 * abs(dy) < abs(dx) < 2.5 * abs(dy) or max(a[1], b[1]) > bottom:
                continue
            mx = (a[0] + b[0]) / 2
            if best is None or mx > best[0]:
                best = (mx, a, b)
    if best is None:
        return None
    _, a, b = best
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    if d[1] < 0:
        d = (-d[0], -d[1])
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    n = (d[1], -d[0])
    if ink_at((mid[0] + 3 * n[0], mid[1] + 3 * n[1]), contours):
        n = (-n[0], -n[1])   # the gap goes on the open side of the tail's edge, not into the tail
    # from beside the tail, up along the edge's line until the whole gap is inside the counter
    for t in range(0, int(2 * upm), 4):
        if all(inside((mid[0] + t * d[0] + o * n[0], mid[1] + t * d[1] + o * n[1]), counter["poly"]) for o in (0.5, GAP / 2, GAP - 0.5)):
            m = (mid[0] + (t + 4) * d[0], mid[1] + (t + 4) * d[1])
            break
    else:
        return None
    ends = run_band(contours, counters, m, d, n, GAP, (-1,))
    if ends is None:
        return None
    return strip(m, d, n, ends[0], 0.0, GAP), None, f"tail seam along ({round(a[0])},{round(a[1])})-({round(b[0])},{round(b[1])})"


def eye_gap(contours, counters, counter):
    """The crossbar of an e comes away from the left side of the bowl, with a gap that follows the bowl's inner curve from
    the eye down to the opening below the crossbar."""
    flat = [(a, b) for a, b in counter["lines"] if abs(a[1] - b[1]) < 0.5 and abs(a[0] - b[0]) > 0.1 * upm]
    if not flat:
        return None
    top = min(flat, key=lambda s: s[0][1])           # the eye's flat bottom is the top of the crossbar
    p1 = min(top, key=lambda p: p[0])                  # its left end, where the bowl's inner curve begins
    below = []
    for c in contours:
        if c in counters:
            continue
        for s, e in c["lines"]:
            if abs(s[1] - e[1]) < 0.5 and 0 < p1[1] - s[1] < 0.3 * upm:
                left = min(s, e, key=lambda p: p[0])
                if abs(left[0] - p1[0]) < 0.05 * upm:
                    below.append((p1[1] - s[1], left, c))
    if not below:
        return None
    _, p2, outer = min(below, key=lambda x: x[0])     # the bottom of the crossbar, and its left end

    def neighbour(poly, p, up):
        i = min(range(len(poly)), key=lambda k: math.hypot(poly[k][0] - p[0], poly[k][1] - p[1]))
        cands = [poly[(i - 1) % len(poly)], poly[(i + 1) % len(poly)]]
        return max(cands, key=lambda q: q[1]) if up else min(cands, key=lambda q: q[1])

    unit = lambda v: (v[0] / math.hypot(*v), v[1] / math.hypot(*v))
    v1 = neighbour(counter["poly"], p1, up=True)       # the bowl's curve going on up from p1
    v2 = neighbour(outer["poly"], p2, up=False)        # and coming up to p2 from below
    t1, t2 = unit((v1[0] - p1[0], v1[1] - p1[1])), unit((p2[0] - v2[0], p2[1] - v2[1]))
    span = math.hypot(p1[0] - p2[0], p1[1] - p2[1])

    def curve(s):   # a smooth curve from p2 up to p1 that leaves and arrives along the bowl's own curve
        h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
        return tuple(h00 * p2[k] + h10 * span * t2[k] + h01 * p1[k] + h11 * span * t1[k] for k in (0, 1))

    edge = [(p2[0] - 2 * t2[0], p2[1] - 2 * t2[1])] + [curve(i / 16) for i in range(17)] + [(p1[0] + 2 * t1[0], p1[1] + 2 * t1[1])]
    band = polygon(edge + [(x + GAP, y) for x, y in reversed(edge)])
    return band, None, f"eye curve from ({round(p2[0])},{round(p2[1])}) to ({round(p1[0])},{round(p1[1])})"


def slit_gap(contours, counters, counter):
    """A slit across the middle of the counter, through the thinnest stroke out to the open, preferring a vertical slit
    on top: for counters no rule covers."""
    xs, ys = [p[0] for p in counter["poly"]], [p[1] for p in counter["poly"]]
    for middle in (0.05, 0.2, 0.5):
        best = None
        for axis in (0, 1):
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
                for sign in (1, -1):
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


def stem_of(path):
    """the left and right edges of the letter's main upright stroke: its longest straight vertical edge, and the one
    across from it that runs alongside it"""
    edges = []
    for c in contours_of(path):
        for a, b in c["lines"]:
            if abs(a[0] - b[0]) < 0.5 and abs(a[1] - b[1]) > 1:
                edges.append((a[0], min(a[1], b[1]), max(a[1], b[1])))
    edges.sort(key=lambda e: e[1] - e[2])
    if not edges:
        return None
    x, y0, y1 = edges[0]
    for ex, ey0, ey1 in edges[1:]:
        overlap = min(y1, ey1) - max(y0, ey0)
        if abs(ex - x) > 0.05 * upm and overlap > 0.5 * (ey1 - ey0):
            return (min(x, ex), max(x, ex), (ey0, ey1) if ex < x else (y0, y1))
    return None


def stencil_four(path):
    """The 4 drawn again with straight strokes of even weight, from the font's own measures: the full-height stem; the
    crossbar, its left part standing a gap away from the stem; and a straight diagonal as heavy as the stem and crossbar
    on average, steep enough that the gap beside the stem only trims its top corner."""
    stem = stem_of(path)
    if stem is None:
        return None
    sl, sr, _ = stem
    x0, _, x1, top = path.bounds
    # the crossbar's top and bottom: the flat edges of the part that reaches past the stem on the right
    stub = sorted(a[1] for c in contours_of(path) for a, b in c["lines"] if abs(a[1] - b[1]) < 0.5 and max(a[0], b[0]) > x1 - 1)
    if len(stub) < 2:
        return None
    cb, ct = stub[0], stub[-1]
    cut = sl - GAP
    weight = ((sr - sl) + (ct - cb)) / 2
    rise = top - ct
    # the slope (run per rise) that brings the diagonal's inner edge to the gap a gap's height below the top
    lo, hi = 0.0, 3.0
    for _ in range(60):
        slope = (lo + hi) / 2
        if x0 + weight * math.hypot(1, slope) + slope * (rise - GAP) < cut:
            lo = slope
        else:
            hi = slope
    across = weight * math.hypot(1, slope)   # the diagonal's width along a level line
    diagonal = polygon([(x0, ct), (x0 + slope * rise, top), (x0 + slope * rise + across, top), (x0 + across, ct)])
    diagonal = pathops.op(diagonal, rect(x0 - 1, ct - 1, cut, top + 1), pathops.PathOp.INTERSECTION)
    r = rect(sl, 0, sr, top)
    for part in (rect(sl, cb, x1, ct), rect(x0, cb, cut, ct), diagonal):
        r = pathops.op(r, part, pathops.PathOp.UNION)
    r.simplify(fix_winding=True)
    return r


def single_story_g(q, j):
    """A single-story g: the q's bowl and stem above the baseline, and below it a hook that curves round out of the stem,
    along the bottom and up to an upright cut end a quarter of the way in under the bowl, as deep as the j's"""
    qs = stem_of(q)
    if qs is None:
        return None
    ql, qr = qs[0], qs[1]
    weight = qr - ql
    depth = j.bounds[1]                                  # how far a descender reaches below the baseline (negative)
    x_end = q.bounds[0] + 0.25 * (ql - q.bounds[0])     # the cut end
    x_low = ql - 0.4 * weight                           # the lowest point of the curve
    inner_low = depth + 0.6 * weight                    # the inside of the hook at its lowest
    end_low, end_high = 0.72 * depth, 0.3 * depth       # the cut end's bottom and top
    hook = pathops.Path()
    pen = Cu2QuPen(hook.getPen(), max_err=0.5)
    pen.moveTo((ql, 2))
    pen.lineTo((qr, 2))
    pen.lineTo((qr, 0))
    # outside: down the stem, round into the bottom, and rising toward the cut end
    pen.curveTo((qr, 0.6 * depth), (x_low + 0.6 * (qr - x_low), depth), (x_low, depth))
    pen.curveTo((x_low - 0.55 * (x_low - x_end), depth), (x_end + 0.16 * (x_low - x_end), depth * 0.93), (x_end, end_low))
    # the cut end, upright like the j's
    pen.lineTo((x_end, end_high))
    # inside: along the top of the hook and round up into the stem
    pen.curveTo((x_end + 0.2 * (x_low - x_end), end_high + 0.6 * (inner_low - end_high)), (x_low - 0.45 * (x_low - x_end), inner_low), (x_low, inner_low))
    pen.curveTo((x_low + 0.6 * (ql - x_low), inner_low), (ql, inner_low + 0.6 * (-8 - inner_low)), (ql, -8))
    pen.closePath()
    hook.simplify(fix_winding=True)
    top = pathops.op(q, rect(ql - 1, -2 * upm, qr + 1, 0), pathops.PathOp.DIFFERENCE)   # the q without its descender
    g = pathops.op(top, hook, pathops.PathOp.UNION)
    g.simplify(fix_winding=True)
    return g


def base_letter(name, chars):
    for ch in chars.get(name, []):
        base = unicodedata.normalize("NFD", ch)[0]
        if base in PLANS:
            return base
    return None


# 2. Build and open the letters. The planned gaps are all worked out on the letter as built; anything still enclosed
# afterwards (the ring of Å, say) gets a slit across its middle. Composite glyphs (accented letters built from parts)
# take the gaps of their parts.
cmap, chars = font.getBestCmap(), {}
for u, gname in cmap.items():
    chars.setdefault(gname, []).append(chr(u))
originals = {n: to_path(n) for n in ("q", "j") if n in glyf}
report = {}
for name in font.getGlyphOrder():
    g = glyf[name]
    if name == ".notdef" or g.isComposite() or g.numberOfContours <= 0:
        continue
    plan = PLANS.get(base_letter(name, chars), [])
    path = to_path(name)
    builds = [s for s in plan if s[0] == "build"]
    if not builds and not counters_of(contours_of(path)):
        continue
    cuts = []
    for s in builds:
        built = stencil_four(path) if s[1] == "stencil 4" else single_story_g(originals["q"], originals["j"])
        if built is not None:
            path = built
            cuts.append(s[1])
    contours = contours_of(path)
    counters = counters_of(contours)
    planned = []
    if counters:
        counter = max(counters, key=lambda c: abs(area(c["poly"])))
        for s in plan:
            gap = None
            if s[0] == "seam":
                gap = seam_gap(contours, counters, counter, s[1], s[2])
            elif s[0] in ("through", "up"):
                gap = through_gap(contours, counters, counter, (1, -1) if s[0] == "through" else (1,))
            elif s[0] == "tail":
                gap = tail_gap(contours, counters, counter)
            elif s[0] == "eye":
                gap = eye_gap(contours, counters, counter)
            else:
                continue
            if gap is None:
                cuts.append(f"{' '.join(s)}: no way found")
            else:
                planned.append(gap)
    for gap in planned:
        path = pathops.op(path, gap[0], pathops.PathOp.DIFFERENCE)
        if gap[1] is not None:
            path = pathops.op(path, gap[1], pathops.PathOp.UNION)
        path.simplify(fix_winding=True)
        cuts.append(gap[2])
    for _ in range(8):
        contours = contours_of(path)
        counters = counters_of(contours)
        if not counters:
            break
        counter = max(counters, key=lambda c: abs(area(c["poly"])))
        gap = slit_gap(contours, counters, counter)
        if gap is None:
            cuts.append("no way out found")
            break
        path = pathops.op(path, gap[0], pathops.PathOp.DIFFERENCE)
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
nm.setName("Archivo Black with a gap only where a letter encloses a counter, following how the letter is built, and a "
           "single-story g, for laser-cut QR code captions. Modified from Archivo Black by Omnibus-Type.", 10, 3, 1, 0x409)
font["head"].fontRevision = 1.0
font.save(out)

print(f"{len(font.getGlyphOrder())} glyphs, {upm} units per em, gaps {round(GAP)} units wide")
for name, cuts in report.items():
    print(f"  {name} {''.join(chars.get(name, []))}: " + "; ".join(cuts))
print("still enclosed:", ", ".join(left) or "nothing")
