#!/usr/bin/env python3
"""Erzeugt das Lochraster-Layout (SVG, Ansicht Bauteilseite) für den Hoval-Adapter V1.

Stick-Variante: J1 ist eine gewinkelte 1x6-Stiftleiste an der linken (schmalen) Kante.
Reihenfolge so, dass Pin 1 links liegt, wenn die Platine mit der Bauteilseite nach oben
in den Port gesteckt wird (Zeichnung um 90° im Uhrzeigersinn gedreht = Blick von oben).
Aufruf: python3 tools/gen_lochraster_layout.py [--unten] > layout.svg
"""
import sys

P = 30            # Rastermaß in px
OX, OY = 240, 50  # Ursprung Loch (0,0)
COLS, ROWS = 16, 12
CL, CR = 7, 10   # Spalten der Optokoppler-Beine (Regler-Seite / ESP-Seite)
S = 3            # Verschiebung der ESP-Seite gegenüber dem ersten Entwurf

def xy(c, r):
    return OX + c * P, OY + r * P

# J1 (Spalte 0): Zeile -> Port-Pin
J1 = {2: 6, 3: 5, 4: 4, 5: 3, 6: 2, 7: 1}
# Stifte 1, 5, 6 werden entfernt: Falsch herum gesteckt kann so nichts kurzschließen
J1_CUT = {1, 5, 6}

# Netze: Polylinien in Lochkoordinaten, Verbindungen auf der Lötseite
NETS = {
    "n-p3": [[(0,5),(1,5)], [(2,5),(3,5)], [(3,1),(7,1),(7,2)]],
    "n-p2": [[(0,6),(1,6)], [(2,6),(2,7)], [(6,7),(6,8),(7,8)]],
    "n-gr": [[(0,4),(1,4),(1,3)], [(1,3),(7,3)], [(4,3),(4,9),(7,9)]],
    "n-5v": [[(13,2),(16,2)], [(16,2),(16,8)], [(13,8),(16,8)], [(15,5),(16,5)]],
    "n-ge": [[(13,3),(15,3)], [(15,3),(15,4)], [(17,3),(17,10)], [(13,9),(17,9)]],
    "n-a":  [[(13,4),(14,4)], [(13,4),(13,6),(15,6)], [(13,5),(14,5)]],
    "n-b":  [[(13,10),(13,11),(18,11)], [(18,11),(18,6)]],
}
# Lackdraht, der die 5-V-Schiene kreuzt (GND der ESP-Seite)
BRIDGE = [(15,3),(17,3)]

def resistor(a, b, label, val):
    return ("R", a, b, label, val)
PARTS = [
    resistor((3,5),(3,1),"R1","1,2 kΩ"),     # liegt über der GND-Leitung (Zeile 3)
    resistor((2,7),(6,7),"R2","1,2 kΩ"),     # liegt über der GND-Leitung (Spalte 4)
    ("RS", (14,5),(15,5),"R3","10 kΩ"),      # stehend
    ("RS", (14,4),(15,4),"R4","18 kΩ"),
    resistor((15,8),(15,11),"R5","10 kΩ"),
    ("RS", (17,10),(18,10),"R6","18 kΩ"),
    ("C", (14,2),(14,3),"C1","100 nF"),
    ("C", (14,8),(14,9),"C2","100 nF"),
]
LEFT_LABELS = set()
LABEL_DY = {"R5": (8, 22), "R1": (-22, -8)}  # Beschriftung verschieben (Name, Wert)
ICS = [("U1", 2, "Pin 3"), ("U2", 8, "Pin 2")]  # Beine in Spalte CL und CR
JUMPERS = [("JP1", [(1,5),(2,5)]), ("JP2", [(1,6),(2,6)])]
J2 = [(15,6,"A"), (16,6,"5V"), (17,6,"GND"), (18,6,"B")]

# ESP-Seite (oben in den Koordinaten des ersten Entwurfs notiert) um S Spalten nach links schieben
def _sh(p):
    c, r = p
    return (c - S, r) if c >= 13 else (c, r)
REGLER_NETS = ("n-p3", "n-p2", "n-gr")
NETS = {k: (v if k in REGLER_NETS else [[_sh(p) for p in pl] for pl in v]) for k, v in NETS.items()}
BRIDGE = [_sh(p) for p in BRIDGE]
PARTS = [(k, _sh(a), _sh(b), l, v) for k, a, b, l, v in PARTS]
J2 = [(c - S, r, l) for c, r, l in J2]

def main():
    out = []
    w, h = OX + (COLS-1)*P + 240, OY*2 + (ROWS-1)*P + 24
    out.append(f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Lochraster-Layout von oben: links an der schmalen Kante die gewinkelte Stiftleiste J1, die in den Debug-Port gesteckt wird, daneben Jumper JP1 und JP2 und die Vorwiderstände R1 und R2. In der Mitte zwei Optokoppler H11L1, rechts Widerstände, Kondensatoren und Stiftleiste J2 zum ESP. Zwischen den Optokoppler-Seiten verläuft die Trennlinie.">')
    x0, y0 = xy(-0.45, -0.6); x1, y1 = xy(COLS-0.4, ROWS-0.4)
    out.append(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" rx="4" class="pcb"/>')
    tx = xy((CL + CR) / 2, 0)[0]
    out.append(f'<line x1="{tx}" y1="{y0-6}" x2="{tx}" y2="{y1+6}" class="iso"/>')
    out.append(f'<text x="{tx}" y="{y1+22}" text-anchor="middle" class="mt" font-size="12">Trennung: hier keine Verbindung</text>')
    out.append(f'<text x="{xy(CL/2,0)[0]}" y="{y0-10}" text-anchor="middle" font-size="13" font-weight="600">Regler-Seite</text>')
    out.append(f'<text x="{xy((CR+COLS-1)/2,0)[0]}" y="{y0-10}" text-anchor="middle" font-size="13" font-weight="600">ESP-Seite</text>')
    for c in range(COLS):
        for r in range(ROWS):
            x, y = xy(c, r)
            out.append(f'<circle cx="{x}" cy="{y}" r="3.2" class="hole"/>')
    for cls, lines in NETS.items():
        for pl in lines:
            pts = " ".join(f"{xy(*p)[0]},{xy(*p)[1]}" for p in pl)
            out.append(f'<polyline points="{pts}" class="cu {cls}"/>')
    (bx0, by0), (bx1, by1) = xy(*BRIDGE[0]), xy(*BRIDGE[1])
    out.append(f'<path d="M{bx0} {by0} C{bx0} {by0-18} {bx1} {by1-18} {bx1} {by1}" class="bridge"/>')
    for kind, a, b, lab, val in PARTS:
        (ax, ay), (bx, by) = xy(*a), xy(*b)
        out.append(f'<line x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" class="lead"/>')
        if kind == "R":
            if ay == by:
                out.append(f'<rect x="{min(ax,bx)+P*0.7}" y="{ay-8}" width="{abs(bx-ax)-P*1.4}" height="16" rx="5" class="body"/>')
                out.append(f'<text x="{(ax+bx)/2}" y="{ay+4}" text-anchor="middle" font-size="11" font-weight="600">{lab} · {val}</text>')
            else:
                top, bot = min(ay, by), max(ay, by)
                out.append(f'<rect x="{ax-8}" y="{top+P*0.6}" width="16" height="{bot-top-P*1.2}" rx="5" class="body"/>')
                left = lab in LEFT_LABELS
                lx, anc = (ax-14, "end") if left else (ax+14, "start")
                d1, d2 = LABEL_DY.get(lab, (-12, 20))
                out.append(f'<text x="{lx}" y="{(top+bot)/2+d1}" text-anchor="{anc}" font-size="11" font-weight="600">{lab}</text>')
                out.append(f'<text x="{lx}" y="{(top+bot)/2+d2}" text-anchor="{anc}" font-size="11">{val}</text>')
        elif kind == "RS":
            out.append(f'<circle cx="{ax}" cy="{ay}" r="8" class="body"/>')
        elif kind == "C":
            out.append(f'<rect x="{ax-6}" y="{min(ay,by)+4}" width="12" height="{abs(by-ay)-8}" rx="3" class="cap"/>')
    for name, top, txt in ICS:
        xa, ya = xy(CL, top); xb, yb = xy(CR, top+2)
        out.append(f'<rect x="{xa+7}" y="{ya-11}" width="{xb-xa-14}" height="{yb-ya+22}" rx="3" class="ic"/>')
        out.append(f'<circle cx="{xa+16}" cy="{ya-2}" r="3" class="dot"/>')
        out.append(f'<text x="{(xa+xb)/2}" y="{(ya+yb)/2-4}" text-anchor="middle" font-size="12" font-weight="600" class="ict">{name}</text>')
        out.append(f'<text x="{(xa+xb)/2}" y="{(ya+yb)/2+10}" text-anchor="middle" font-size="9.5" class="ict">H11L1</text>')
        out.append(f'<text x="{(xa+xb)/2}" y="{(ya+yb)/2+22}" text-anchor="middle" font-size="9.5" class="ict">{txt}</text>')
        for i in range(3):
            for c in (CL, CR):
                x, y = xy(c, top+i)
                out.append(f'<rect x="{x-4}" y="{y-4}" width="8" height="8" class="pin"/>')
    # J1 gewinkelt: Körper auf der Platine, Stifte ragen links über die Kante
    edge = xy(-0.45, 0)[0]
    for r, pin in J1.items():
        x, y = xy(0, r)
        cut = pin in J1_CUT
        out.append(f'<line x1="{x}" y1="{y}" x2="{edge-(6 if cut else 58)}" y2="{y}" class="{"apin cut" if cut else "apin"}"/>')
        out.append(f'<rect x="{x-P/2+2}" y="{y-P/2+2}" width="{P-4}" height="{P-4}" rx="2" class="hdr"/>')
        out.append(f'<rect x="{x-3.5}" y="{y-3.5}" width="7" height="7" class="pin"/>')
        nc = cut
        lab = "Stift entfernen" if cut else {4:"GND",3:"TX",2:"Daten"}[pin]
        out.append(f'<text x="{edge-66}" y="{y+4}" text-anchor="end" font-size="12" class="{"mt" if nc else ""}">Pin {pin} · {lab}</text>')
    out.append(f'<text x="{edge-66}" y="{xy(0,1)[1]+4}" text-anchor="end" font-size="12" font-weight="600">J1 gewinkelt</text>')
    out.append(f'<text x="{edge-66}" y="{xy(0,8.3)[1]+4}" text-anchor="end" font-size="12" font-weight="600">← in den Port</text>')
    for name, cells in JUMPERS:
        for c, r in cells:
            x, y = xy(c, r)
            out.append(f'<rect x="{x-P/2+2}" y="{y-P/2+2}" width="{P-4}" height="{P-4}" rx="2" class="jp"/>')
            out.append(f'<rect x="{x-3.5}" y="{y-3.5}" width="7" height="7" class="pin"/>')
    for c, r, lab in J2:
        x, y = xy(c, r)
        out.append(f'<rect x="{x-P/2+2}" y="{y-P/2+2}" width="{P-4}" height="{P-4}" rx="2" class="hdr"/>')
        out.append(f'<rect x="{x-3.5}" y="{y-3.5}" width="7" height="7" class="pin"/>')
        out.append(f'<text x="{x}" y="{y-18}" text-anchor="middle" font-size="11" font-weight="600">{lab}</text>')
    T = []
    def t(c, r, s, anchor="start", dx=0, dy=4, cls="", size=12, weight=None):
        x, y = xy(c, r)
        wt = f' font-weight="{weight}"' if weight else ""
        T.append(f'<text x="{x+dx}" y="{y+dy}" text-anchor="{anchor}" font-size="{size}"{wt} class="{cls}">{s}</text>')
    t(1.5, 4.45, "JP1", "middle", dy=0, size=11, weight="600")
    t(1.5, 7.0, "JP2", "middle", dy=0, size=11, weight="600")
    t(COLS-1, 6, "J2 → ESP", dx=30, weight="600")
    t(COLS-1, 7, "A = Pin 3 → G1 (gelb)", dx=30, size=11)
    t(COLS-1, 7.6, "B = Pin 2 → G2 (weiß)", dx=30, size=11)
    t(COLS-1, 8.2, "5V rot · GND schwarz", dx=30, size=11)
    t(14-S, 5, "R3", "middle", dy=-11, size=10, weight="600")
    t(14-S, 4, "R4", "end", dx=-10, dy=-8, size=10, weight="600")
    t(17.5-S, 10, "R6", "middle", dy=24, size=10, weight="600")
    t(14-S, 2, "C1", "end", dx=-9, dy=-7, size=10, weight="600")
    t(14-S, 8, "C2", "end", dx=-9, dy=-7, size=10, weight="600")
    t(16-S, 1, "Lackdraht kreuzt 5 V", "middle", dy=0, size=10, cls="brt")
    out += T
    out.append("</svg>")
    return "\n".join(out)

# ---------------------------------------------------------------------------
# Ansicht von unten (Lötseite): horizontal gespiegelt, J1 rechts
BX, BY = 70, 50

def bxy(c, r):
    return BX + (COLS - 1 - c) * P, BY + r * P

def pads():
    """Alle Lötpunkte: (Spalte, Zeile, Kurzbeschriftung)."""
    out = []
    for r, pin in J1.items():
        if pin not in J1_CUT:
            out.append((0, r, f"J1.{pin}"))
    for name, cells in JUMPERS:
        for i, (c, r) in enumerate(cells, 1):
            out.append((c, r, f"{name}"))
    for kind, a, b, lab, val in PARTS:
        out.append((*a, lab)); out.append((*b, lab))
    for name, top, _ in ICS:
        for i in range(3):
            out.append((CL, top + i, f"{name}.{i+1}"))
            out.append((CR, top + i, f"{name}.{6-i}"))
    for c, r, lab in J2:
        out.append((c, r, f"J2 {lab}"))
    return out

def main_bottom():
    out = []
    w, h = BX + (COLS-1)*P + 250, BY*2 + (ROWS-1)*P + 24
    out.append(f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Lochraster-Layout von unten, also die Lötseite: gespiegelt, J1 liegt jetzt am rechten Rand. Gezeichnet sind die Lötpunkte mit Bauteilnamen und die Verbindungsdrähte aus Kupferlackdraht.">')
    x0, y0 = bxy(COLS-0.4, -0.6); x1, y1 = bxy(-0.45, ROWS-0.4)
    out.append(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" rx="4" class="pcb"/>')
    tx = bxy((CL + CR) / 2, 0)[0]
    out.append(f'<line x1="{tx}" y1="{y0-6}" x2="{tx}" y2="{y1+6}" class="iso"/>')
    out.append(f'<text x="{tx}" y="{y1+22}" text-anchor="middle" class="mt" font-size="12">Trennung: hier keine Verbindung</text>')
    out.append(f'<text x="{bxy(CL/2,0)[0]}" y="{y0-10}" text-anchor="middle" font-size="13" font-weight="600">Regler-Seite</text>')
    out.append(f'<text x="{bxy((CR+COLS-1)/2,0)[0]}" y="{y0-10}" text-anchor="middle" font-size="13" font-weight="600">ESP-Seite</text>')
    # Bauteilumrisse (liegen auf der anderen Seite) nur angedeutet
    for name, top, _ in ICS:
        xa, ya = bxy(CR, top); xb, yb = bxy(CL, top+2)
        out.append(f'<rect x="{xa+7}" y="{ya-11}" width="{xb-xa-14}" height="{yb-ya+22}" rx="3" class="ghost"/>')
        out.append(f'<text x="{(xa+xb)/2}" y="{(ya+yb)/2+4}" text-anchor="middle" font-size="12" font-weight="600" class="mt">{name}</text>')
    for c in range(COLS):
        for r in range(ROWS):
            x, y = bxy(c, r)
            out.append(f'<circle cx="{x}" cy="{y}" r="3.2" class="hole"/>')
    # J1-Stifte ragen rechts über die Kante
    edge = bxy(-0.45, 0)[0]
    for r, pin in J1.items():
        x, y = bxy(0, r)
        cut = pin in J1_CUT
        out.append(f'<line x1="{edge+2}" y1="{y}" x2="{edge+(6 if cut else 58)}" y2="{y}" class="{"apin cut" if cut else "apin"}"/>')
        lab = "Stift entfernt" if cut else {4:"GND",3:"TX",2:"Daten"}[pin]
        out.append(f'<text x="{edge+66}" y="{y+4}" font-size="12" class="{"mt" if cut else ""}">Pin {pin} · {lab}</text>')
    out.append(f'<text x="{edge+66}" y="{bxy(0,1)[1]+4}" font-size="12" font-weight="600">J1 (Körper oben)</text>')
    out.append(f'<text x="{edge+66}" y="{bxy(0,8.3)[1]+4}" font-size="12" font-weight="600">in den Port →</text>')
    for cls, lines in NETS.items():
        for pl in lines:
            pts = " ".join(f"{bxy(*p)[0]},{bxy(*p)[1]}" for p in pl)
            out.append(f'<polyline points="{pts}" class="cu {cls}"/>')
    (bx0, by0), (bx1, by1) = bxy(*BRIDGE[0]), bxy(*BRIDGE[1])
    out.append(f'<path d="M{bx0} {by0} C{bx0} {by0-18} {bx1} {by1-18} {bx1} {by1}" class="bridge"/>')
    seen = {}
    for c, r, lab in pads():
        seen.setdefault((c, r), lab)
    for (c, r), lab in seen.items():
        x, y = bxy(c, r)
        out.append(f'<circle cx="{x}" cy="{y}" r="6.5" class="pad"/>')
    # Beschriftung: IC-Pins mit Nummer, sonst Bauteilname
    done = set()
    for (c, r), lab in seen.items():
        x, y = bxy(c, r)
        if lab.startswith("U"):
            n = lab.split(".")[1]
            dx = 11 if c == CL else -11
            anc = "start" if c == CL else "end"
            out.append(f'<text x="{x+dx}" y="{y+13}" text-anchor="{anc}" font-size="9.5" class="pl">{n}</text>')
        elif lab.startswith("J2"):
            out.append(f'<text x="{x}" y="{y+22}" text-anchor="middle" font-size="11" font-weight="600">{lab[3:]}</text>')
        elif lab.startswith("J1"):
            pass
        elif lab not in done:
            done.add(lab)
            out.append(f'<text x="{x+8}" y="{y-8}" font-size="9.5" class="pl">{lab}</text>')
    tb = bxy(16-S, 1)
    out.append(f'<text x="{tb[0]}" y="{tb[1]}" text-anchor="middle" font-size="10" class="brt">Lackdraht kreuzt 5 V</text>')
    out.append("</svg>")
    return "\n".join(out)

if __name__ == "__main__":
    sys.stdout.write(main_bottom() if "--unten" in sys.argv else main())
