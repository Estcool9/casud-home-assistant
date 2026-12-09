# SPDX-License-Identifier: MIT
# Adapted from Rundata (Copyright 2026 bLd75), commit d6c9672ef78309f063b162bbf25517dc552b76c1.
# See THIRD_PARTY_LICENSE for full MIT notice.
from datetime import date, timedelta
import numpy as np
DPI = 150
COLOURS = {"OM": (75, 186, 60), "CS": (250, 186, 35), "DV": (203, 196, 196), "EN": (100, 52, 28)}
DIST = {"OM": 45, "CS": 45, "DV": 16, "EN": 45}
BAND = (208, 218, 212)

def holidays(year):
    """The public holidays at La Réunion (Easter by the Anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, kk = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - kk) % 7
    m = (a + 11 * h + 22 * l) // 451
    easter = date(year, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)
    return sorted([date(year, 1, 1), easter + timedelta(1), date(year, 5, 1), date(year, 5, 8), easter + timedelta(39),
                   easter + timedelta(50), date(year, 7, 14), date(year, 8, 15), date(year, 11, 1), date(year, 11, 11),
                   date(year, 12, 20), date(year, 12, 25)])


def runs(v, gap=2):
    """The runs of True in v, as (first, last), joined over gaps of `gap` at most."""
    out, s, p = [], None, None
    for i in np.flatnonzero(v):
        if s is None or i > p + gap:
            if s is not None:
                out.append((s, p))
            s = i
        p = i
    if s is not None:
        out.append((s, p))
    return out


def near(a, c, d):
    return np.abs(a - np.array(c)).sum(2) < d


def read_page(a, year, months, fer, name):
    """{kind: [dates]} of one page of six months (an RGB array)."""
    w = a.shape[1]
    coloured = near(a, COLOURS["OM"], DIST["OM"]) | near(a, COLOURS["CS"], DIST["CS"]) | near(a, COLOURS["EN"], DIST["EN"])
    coloured[:, :w // 4] = coloured[:, 3 * w // 4:] = False
    # The months' columns of symbols: two symbols side by side make one column (groups less than 40 px apart joined),
    # the usual place being the right one, half a symbol from the right edge.
    cols = [int(e) - 11 for s, e in runs(coloured.any(0), 40) if e - s > 8]
    if len(cols) != len(months):
        raise ValueError(f"{name} : {len(cols)} colonnes de symboles au lieu de {len(months)}")
    out = {}
    for m, cx in zip(months, cols):
        days = (date(year + m // 12, m % 12 + 1, 1) - timedelta(1)).day
        sundays = [d for d in range(1, days + 1) if date(year, m, d).weekday() == 6]
        # The Sundays' grey band, read between the number and the symbol; a holiday's « Férié », red, covers it there.
        # Tampon D's second page has a lighter grey (220, 232, 224), 40 away (26/11/2026); white is 127 away, the nearest
        # other light grey 70: under 50.
        ys = [(s + e) / 2 for s, e in runs(near(a[:, cx - 34:cx - 14], BAND, 50).sum(1) > 12) if e - s > 10]
        seen = [d for d in sundays if date(year, m, d) not in fer]
        found = seen if len(ys) == len(seen) else sundays if len(ys) == len(sundays) else None
        if not found:
            raise ValueError(f"{name} : mois {m}, {len(ys)} dimanches lus sur {len(sundays)}")
        step, y1 = np.polyfit(np.array(found) - 1, ys, 1)
        if not 26 < step < 29.5 or max(abs(y1 + (d - 1) * step - y) for d, y in zip(found, ys)) > 3:
            raise ValueError(f"{name} : mois {m}, lignes irrégulières")
        win = a[:, cx - 42:cx + 18]
        masks = {k: near(win, COLOURS[k], DIST[k]) for k in COLOURS}
        # The garden waste's disc has a green ring, the household waste's colour: the green within 5 px of its grey goes.
        ring = masks["DV"].copy()
        for dy in range(-5, 6):
            for dx in range(-5, 6):
                ring |= np.roll(np.roll(masks["DV"], dy, 0), dx, 1)
        masks["OM"] &= ~ring
        marks = []
        for k, mk in masks.items():
            for s, e in runs(mk.sum(1) >= 3):
                if e - s < 8:
                    continue
                if e - s > 26:
                    raise ValueError(f"{name} : mois {m}, symbole {k} trop haut")
                marks.append((k, (s + e) / 2))
        if not marks:
            raise ValueError(f"{name} : mois {m}, aucun symbole")
        first = [int(round((y - y1) / step)) + 1 for _, y in marks]
        step2, y2 = np.polyfit(np.array(first) - 1, [y for _, y in marks], 1) if len(set(first)) > 1 else (step, y1)
        for (k, y), d0 in zip(marks, first):
            d = int(round((y - y2) / step2)) + 1
            # 6.2 px off its row seen (26/11/2026, Saint-Joseph H, Tampon Centre and H), the next row 27.5 px away: 8 at most.
            if d != d0 or abs(y2 + (d - 1) * step2 - y) > 8 or not 1 <= d <= days:
                raise ValueError(f"{name} : mois {m}, symbole {k} hors de sa ligne")
            if d in sundays or date(year, m, d) in fer:
                raise ValueError(f"{name} : {k} le {d}/{m}, un dimanche ou un jour férié")
            out.setdefault(k, set()).add(date(year, m, d))
    return out


# PDFium supports HA OS/Container without installing Poppler on the host.
from threading import Lock
import pypdfium2 as pdfium

_PDF_LOCK = Lock()


def extract_pdf(body, year, name):
    """Return extracted day numbers and PDF text; PDFium is not thread-safe."""
    with _PDF_LOCK:
        doc = pdfium.PdfDocument(body)
        try:
            if len(doc) != 2:
                raise ValueError("unexpected_page_count")
            fer = set(holidays(year))
            res = {}
            texts = []
            for i in range(2):
                page = doc[i]
                try:
                    w, h = page.get_size()
                    if w <= 0 or h <= 0 or w * h * (DPI / 72) ** 2 > 6_000_000:
                        raise ValueError("unexpected_pdf_dimensions")
                    tp = page.get_textpage()
                    try:
                        texts.append(tp.get_text_range())
                    finally:
                        tp.close()
                    bm = page.render(scale=DPI/72, rev_byteorder=True, fill_color=(255,255,255,255))
                    try:
                        a = bm.to_numpy()[:, :, :3].astype(int)
                        for k, values in read_page(a, year, list(range(6*i+1, 6*i+7)), fer, name).items():
                            res.setdefault(k, set()).update(values)
                    finally:
                        bm.close()
                finally:
                    page.close()
            out = {k: sorted(d.timetuple().tm_yday for d in v) for k,v in sorted(res.items())}
            if len(out.get("OM", [])) < 50 or not 20 <= len(out.get("CS", [])) <= 60:
                raise ValueError("incomplete_calendar")
            return out, " ".join(texts)
        finally:
            doc.close()
