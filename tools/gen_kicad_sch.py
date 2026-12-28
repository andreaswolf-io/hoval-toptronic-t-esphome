#!/usr/bin/env python3
"""Erzeugt das KiCad-Projekt hardware/hoval-adapter/ (Schaltplan der Adapterplatine V1).

Die Symbole werden aus den Bibliotheken der installierten KiCad-Version eingebettet.
Alle Verbindungen sind echte Drähte (keine Netz-Labels). Verbindungspunkte (Junctions)
werden automatisch gesetzt. Vor dem Schreiben wird geprüft, dass jeder Pin auf einem
Drahtende liegt und kein Draht mitten auf einem anderen endet.

Aufbau: Kanal B (Port-Pin 2, U2) oben, Kanal A (Port-Pin 3, U1) unten, U1 gespiegelt,
damit beide GND-Pins zur Mitte zeigen.
Aufruf: python3 tools/gen_kicad_sch.py [Pfad zu KiCad SharedSupport]
"""
import json, math, os, re, sys, uuid
from collections import Counter

SUPPORT = sys.argv[1] if len(sys.argv) > 1 else "/Applications/KiCad/KiCad.app/Contents/SharedSupport"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTDIR = os.path.join(ROOT, "hardware", "hoval-adapter")
NAME = "hoval-adapter"
NS = uuid.UUID("6f1d2c1e-6b9a-4c35-9a4b-0d1c2e3f4a5b")
ROOT_UUID = str(uuid.uuid5(NS, "root"))

def uid(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))

# ---------- Bibliothek lesen ----------
def block(text, start):
    d, instr, i = 0, False, start
    while True:
        ch = text[i]
        if ch == '"' and text[i - 1] != "\\":
            instr = not instr
        elif not instr:
            if ch == "(":
                d += 1
            elif ch == ")":
                d -= 1
                if d == 0:
                    return text[start:i + 1]
        i += 1

_libcache = {}
def lib_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib not in _libcache:
        _libcache[lib] = open(os.path.join(SUPPORT, "symbols", f"{lib}.kicad_sym"), encoding="utf-8").read()
    text = _libcache[lib]
    m = re.search(r'\n\t\(symbol "' + re.escape(name) + r'"\n', text)
    if not m:
        raise SystemExit(f"Symbol {lib_id} nicht gefunden")
    blk = block(text, m.start() + 2)
    if "(extends " in blk:
        raise SystemExit(f"Symbol {lib_id} erweitert ein anderes Symbol, nicht unterstützt")
    pins = {}
    for pm in re.finditer(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\).*?\(number "([^"]+)"', blk, re.S):
        pins[pm.group(5)] = (float(pm.group(2)), float(pm.group(3)), pm.group(1))
    return blk.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1), pins

# ---------- Bauteile ----------
FP_R_H10 = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
FP_R_H7 = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
FP_R_V = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical"
FP_C = "Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm"
FP_DIP = "Package_DIP:DIP-6_W7.62mm_Socket"
FP_HDR = "Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_{o}"

# Koordinaten in mm (Raster 1,27). rot: Drehung in Grad, mirror: None/"x"/"y"
# (Ref, lib_id, Wert, Footprint, x, y, rot, mirror, Zusatzfelder, NC-Pins)
PARTS = [
    ("J1", "Connector_Generic:Conn_01x06", "Debug-Port (gewinkelt)", FP_HDR.format(n=6, o="Horizontal"),
     30.48, 88.9, 0, "y", {"Hinweis": "Stifte 1, 5, 6 entfernen"}, ["1", "5", "6"]),
    # Kanal B (Port-Pin 2) oben
    ("JP2", "Jumper:Jumper_2_Open", "Jumper Kanal B", FP_HDR.format(n=2, o="Vertical"), 53.34, 63.5, 0, None, {}, []),
    ("R2", "Device:R", "1k2", FP_R_H10, 71.12, 63.5, 90, None, {}, []),
    ("U2", "Isolator:H11L1", "H11L1", FP_DIP, 101.6, 66.04, 0, None, {"MPN": "H11L1M", "Hersteller": "onsemi"}, []),
    ("R5", "Device:R", "10k", FP_R_H7, 124.46, 57.15, 0, None, {}, []),
    ("R6", "Device:R", "18k", FP_R_V, 124.46, 76.2, 0, None, {}, []),
    # Kanal A (Port-Pin 3) unten, U1 gespiegelt
    ("JP1", "Jumper:Jumper_2_Open", "Jumper Kanal A", FP_HDR.format(n=2, o="Vertical"), 53.34, 114.3, 0, None, {}, []),
    ("R1", "Device:R", "1k2", FP_R_H10, 71.12, 114.3, 90, None, {}, []),
    ("U1", "Isolator:H11L1", "H11L1", FP_DIP, 101.6, 111.76, 0, "x", {"MPN": "H11L1M", "Hersteller": "onsemi"}, []),
    ("R4", "Device:R", "18k", FP_R_V, 124.46, 101.6, 0, None, {}, []),
    ("R3", "Device:R", "10k", FP_R_V, 124.46, 120.65, 0, None, {}, []),
    # Abblock-Kondensatoren an der 5-V-Zuleitung von J2
    ("C2", "Device:C", "100n", FP_C, 137.16, 95.25, 0, None, {}, []),
    ("C1", "Device:C", "100n", FP_C, 147.32, 95.25, 0, None, {}, []),
    # J2 gespiegelt: von oben nach unten Pin 4 (B), 3 (GND), 2 (5V), 1 (A)
    ("J2", "Connector_Generic:Conn_01x04", "ESP (Grove)", FP_HDR.format(n=4, o="Vertical"), 160.02, 91.44, 0, "x",
     {"Hinweis": "1 gelb G1 = A, 2 rot 5V, 3 schwarz GND, 4 weiß G2 = B"}, []),
    ("#FLG01", "power:PWR_FLAG", "PWR_FLAG", "", 139.7, 50.8, 0, None, {}, []),
    ("#FLG02", "power:PWR_FLAG", "PWR_FLAG", "", 132.08, 88.9, 0, None, {}, []),
]

LABEL_LEFT = {"C1", "C2"}  # Beschriftung links vom Symbol

# Drähte als Polylinien, nach Netz gruppiert (Netzname nur zur Lesbarkeit)
WIRES = {
    "PIN2": [[(35.56, 86.36), (40.64, 86.36), (40.64, 63.5), (48.26, 63.5)]],
    "PIN2_SW": [[(58.42, 63.5), (67.31, 63.5)]],
    "LED_B": [[(74.93, 63.5), (93.98, 63.5)]],
    "PIN3_TX": [[(35.56, 88.9), (43.18, 88.9), (43.18, 114.3), (48.26, 114.3)]],
    "PIN3_SW": [[(58.42, 114.3), (67.31, 114.3)]],
    "LED_A": [[(74.93, 114.3), (93.98, 114.3)]],
    "GND_REGLER": [
        [(35.56, 91.44), (88.9, 91.44)],          # kreuzt PIN3_TX ohne Verbindung
        [(88.9, 68.58), (88.9, 91.44)], [(88.9, 91.44), (88.9, 109.22)],
        [(88.9, 68.58), (93.98, 68.58)], [(88.9, 109.22), (93.98, 109.22)],
    ],
    "5V_ESP": [
        [(101.6, 58.42), (101.6, 50.8)],
        [(101.6, 50.8), (124.46, 50.8)], [(124.46, 50.8), (139.7, 50.8)], [(139.7, 50.8), (170.18, 50.8)],
        [(170.18, 50.8), (170.18, 127.0)],
        [(101.6, 119.38), (101.6, 127.0)],
        [(101.6, 127.0), (124.46, 127.0)], [(124.46, 127.0), (134.62, 127.0)], [(134.62, 127.0), (170.18, 127.0)],
        [(124.46, 53.34), (124.46, 50.8)], [(124.46, 124.46), (124.46, 127.0)],
        [(154.94, 91.44), (149.86, 91.44), (149.86, 101.6)],
        [(149.86, 101.6), (147.32, 101.6)], [(147.32, 101.6), (137.16, 101.6)], [(137.16, 101.6), (134.62, 101.6)],
        [(134.62, 101.6), (134.62, 127.0)],       # kreuzt A ohne Verbindung
        [(137.16, 99.06), (137.16, 101.6)], [(147.32, 99.06), (147.32, 101.6)],
    ],
    "GND_ESP": [
        [(101.6, 73.66), (101.6, 88.9)], [(101.6, 104.14), (101.6, 88.9)],
        [(101.6, 88.9), (124.46, 88.9)], [(124.46, 88.9), (132.08, 88.9)], [(132.08, 88.9), (137.16, 88.9)],
        [(137.16, 88.9), (147.32, 88.9)], [(147.32, 88.9), (154.94, 88.9)],
        [(124.46, 80.01), (124.46, 88.9)], [(124.46, 88.9), (124.46, 97.79)],
        [(137.16, 88.9), (137.16, 91.44)], [(147.32, 88.9), (147.32, 91.44)],
    ],
    "B": [
        [(109.22, 66.04), (124.46, 66.04)], [(124.46, 66.04), (147.32, 66.04), (147.32, 86.36), (154.94, 86.36)],
        [(124.46, 60.96), (124.46, 66.04)], [(124.46, 66.04), (124.46, 72.39)],
    ],
    "A": [
        [(109.22, 111.76), (124.46, 111.76)], [(124.46, 111.76), (152.4, 111.76), (152.4, 93.98), (154.94, 93.98)],
        [(124.46, 105.41), (124.46, 111.76)], [(124.46, 111.76), (124.46, 116.84)],
    ],
}

TEXTS = [
    (30.48, 40.64, "Regler-Seite (Debug-Port)"),
    (114.3, 40.64, "ESP-Seite (AtomS3 über Grove)"),
    (30.48, 139.7, "Galvanische Trennung im H11L1: GND_REGLER (Port-Pin 4) und GND_ESP sind nicht verbunden. Nur lesen, Port-Pin 5 (RX) bleibt frei."),
    (30.48, 143.51, "Signal am ESP invertiert: in ESPHome rx_pin mit inverted: true. Lochraster-Layout: adapter-lochraster.html"),
    (30.48, 147.32, "Leitungskreuzungen ohne Punkt sind nicht verbunden."),
]

def r2(v):
    return round(v + 0.0, 2)

def pin_pos(part, pins):
    _, _, _, _, X, Y, rot, mirror, _, _ = part
    out = {}
    for num, (px, py, etype) in pins.items():
        if mirror == "x":
            py = -py
        elif mirror == "y":
            px = -px
        a = math.radians(rot)
        rx, ry = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
        out[num] = ((r2(X + rx), r2(Y - ry)), etype)
    return out

def effects(hide=False, justify=None):
    j = f"\n\t\t\t\t(justify {justify})" if justify else ""
    h = "\n\t\t\t\t(hide yes)" if hide else ""
    return f"(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){j}{h}\n\t\t\t)"

def prop(name, value, x, y, hide=False, angle=0, justify=None):
    return f'\t\t(property "{name}" "{value}"\n\t\t\t(at {r2(x)} {r2(y)} {angle})\n\t\t\t{effects(hide, justify)}\n\t\t)'

def segments():
    for net, polys in WIRES.items():
        for pl in polys:
            for a, b in zip(pl, pl[1:]):
                yield net, (r2(a[0]), r2(a[1])), (r2(b[0]), r2(b[1]))

def on_interior(p, a, b):
    (x, y), (x0, y0), (x1, y1) = p, a, b
    if x0 == x1 == x:
        return min(y0, y1) < y < max(y0, y1)
    if y0 == y1 == y:
        return min(x0, x1) < x < max(x0, x1)
    return False

def main():
    libs, pinmaps = {}, {}
    for p in PARTS:
        if p[1] not in libs:
            libs[p[1]], pinmaps[p[1]] = lib_symbol(p[1])

    segs = list(segments())
    for net, a, b in segs:
        if a[0] != b[0] and a[1] != b[1]:
            raise SystemExit(f"Schräger Draht in {net}: {a} {b}")
    ends = Counter()
    for _, a, b in segs:
        ends[a] += 1; ends[b] += 1

    # Prüfung 1: jeder Pin (außer NC) liegt auf einem Drahtende
    pinpoints = Counter()
    errors = []
    for part in PARTS:
        ref, lib_id, nc = part[0], part[1], part[9]
        for num, (pt, etype) in pin_pos(part, pinmaps[lib_id]).items():
            if num in nc or etype == "no_connect":
                continue
            pinpoints[pt] += 1
            if pt not in ends:
                errors.append(f"{ref} Pin {num} bei {pt} hat keinen Draht")
    # Prüfung 2: kein Drahtende oder Pin mitten auf einem anderen Draht (T ohne Teilung)
    for pt in set(ends) | set(pinpoints):
        for net, a, b in segs:
            if on_interior(pt, a, b):
                errors.append(f"Punkt {pt} liegt mitten auf Draht {net} {a}-{b}")
    # Prüfung 3: lose Drahtenden
    for pt, n in ends.items():
        if n == 1 and pt not in pinpoints:
            errors.append(f"loses Drahtende bei {pt}")
    if errors:
        raise SystemExit("Fehler im Schaltplan-Entwurf:\n  " + "\n  ".join(errors))

    items = []
    for part in PARTS:
        ref, lib_id, val, fp, X, Y, rot, mirror, extra, nc = part
        power = ref.startswith("#")
        mir = f"\n\t\t(mirror {mirror})" if mirror else ""
        lines = [f'\t(symbol\n\t\t(lib_id "{lib_id}")\n\t\t(at {X} {Y} {rot}){mir}\n\t\t(unit 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom {"no" if power else "yes"})\n\t\t(on_board {"no" if power else "yes"})\n\t\t(dnp no)\n\t\t(uuid "{uid("sym", ref)}")']
        # Beschriftung neben dem Symbol
        if rot == 90:
            lines.append(prop("Reference", ref, X, Y - 2.54, hide=power, angle=90))
            lines.append(prop("Value", val, X, Y + 2.54, hide=power, angle=90))
        elif ref in LABEL_LEFT:
            lines.append(prop("Reference", ref, X - 2.54, Y - 1.27, hide=power, justify="right"))
            lines.append(prop("Value", val, X - 2.54, Y + 1.27, hide=power, justify="right"))
        elif lib_id.startswith("Isolator"):
            lines.append(prop("Reference", ref, X + 3.81, Y - 10.16 if mirror is None else Y + 10.16, hide=power))
            lines.append(prop("Value", val, X + 3.81, Y + 10.16 if mirror is None else Y - 10.16, hide=power))
        elif lib_id.startswith("Connector"):
            lines.append(prop("Reference", ref, X, Y - 10.16, hide=power))
            lines.append(prop("Value", val, X, Y + 12.7, hide=power))
        elif lib_id.startswith("Jumper"):
            lines.append(prop("Reference", ref, X, Y - 3.81, hide=power))
            lines.append(prop("Value", val, X, Y + 3.81, hide=power))
        else:
            lines.append(prop("Reference", ref, X + 3.81, Y - 1.27, hide=power))
            lines.append(prop("Value", val, X + 3.81, Y + 1.27, hide=power))
        lines.append(prop("Footprint", fp, X, Y, hide=True))
        lines.append(prop("Datasheet", "~", X, Y, hide=True))
        for k, v in extra.items():
            lines.append(prop(k, v, X, Y, hide=True))
        for num in sorted(pinmaps[lib_id]):
            lines.append(f'\t\t(pin "{num}"\n\t\t\t(uuid "{uid("pin", ref, num)}")\n\t\t)')
        lines.append(f'\t\t(instances\n\t\t\t(project "{NAME}"\n\t\t\t\t(path "/{ROOT_UUID}"\n\t\t\t\t\t(reference "{ref}")\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)')
        items.append("\n".join(lines))
        for num in nc:
            pt = pin_pos(part, pinmaps[lib_id])[num][0]
            items.append(f'\t(no_connect\n\t\t(at {pt[0]} {pt[1]})\n\t\t(uuid "{uid("nc", ref, num)}")\n\t)')

    for i, (net, a, b) in enumerate(segs):
        items.append(f'\t(wire\n\t\t(pts\n\t\t\t(xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "{uid("w", net, i)}")\n\t)')
    # Verbindungspunkte: wo drei oder mehr Drahtenden/Pins zusammenkommen
    for pt in sorted(set(ends)):
        if ends[pt] + pinpoints[pt] >= 3:
            items.append(f'\t(junction\n\t\t(at {pt[0]} {pt[1]})\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n\t\t(uuid "{uid("j", pt)}")\n\t)')
    for i, (x, y, t) in enumerate(TEXTS):
        items.append(f'\t(text "{t}"\n\t\t(exclude_from_sim no)\n\t\t(at {x} {y} 0)\n\t\t{effects(justify="left bottom")}\n\t\t(uuid "{uid("txt", i)}")\n\t)')

    libtxt = "\n".join("\t\t" + s.replace("\n", "\n\t") for s in libs.values())
    sch = f'''(kicad_sch
\t(version 20250114)
\t(generator "eeschema")
\t(generator_version "9.0")
\t(uuid "{ROOT_UUID}")
\t(paper "A4")
\t(title_block
\t\t(title "Hoval Debug-Port Adapter V1")
\t\t(date "2026-12-20")
\t\t(rev "2")
\t\t(comment 1 "Lochraster, nur lesen, 2x H11L1")
\t\t(comment 2 "Erzeugt mit tools/gen_kicad_sch.py, Änderungen dort vornehmen")
\t)
\t(lib_symbols
{libtxt}
\t)
{chr(10).join(items)}
\t(sheet_instances
\t\t(path "/"
\t\t\t(page "1")
\t\t)
\t)
\t(embedded_fonts no)
)
'''
    os.makedirs(OUTDIR, exist_ok=True)
    with open(os.path.join(OUTDIR, f"{NAME}.kicad_sch"), "w", encoding="utf-8") as f:
        f.write(sch)
    pro = os.path.join(OUTDIR, f"{NAME}.kicad_pro")
    if not os.path.exists(pro):
        data = json.load(open(os.path.join(SUPPORT, "template", "kicad.kicad_pro")))
        data.setdefault("meta", {})["filename"] = f"{NAME}.kicad_pro"
        json.dump(data, open(pro, "w"), indent=2)
    n_j = sum(1 for pt in ends if ends[pt] + pinpoints[pt] >= 3)
    print(f"geschrieben: {OUTDIR} ({len(segs)} Drahtstücke, {n_j} Verbindungspunkte)")

if __name__ == "__main__":
    main()
