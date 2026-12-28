#!/usr/bin/env python3
"""Vergleicht die Netzliste des KiCad-Schaltplans mit dem Lochraster-Layout.

1. kicad-cli exportiert die Netzliste (XML) aus hardware/hoval-adapter/hoval-adapter.kicad_sch.
2. Aus tools/gen_lochraster_layout.py werden die echten Verbindungen berechnet
   (Drahtzüge + Brücke, getrennt durch Bauteile).
3. Jedes Bauteil-Beinchen wird einem Netz zugeordnet; beide Netzlisten müssen
   dieselbe Aufteilung der Beinchen ergeben.
Aufruf: python3 tools/check_kicad_vs_layout.py
"""
import importlib.util, os, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCH = os.path.join(ROOT, "hardware", "hoval-adapter", "hoval-adapter.kicad_sch")

KICAD_CLI = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

def kicad_nets():
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "net.xml")
        subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tree = ET.parse(out)
    nets = {}
    for net in tree.iter("net"):
        nodes = {(n.get("ref"), n.get("pin")) for n in net.iter("node") if not n.get("ref").startswith("#")}
        if nodes:
            nets[net.get("name")] = nodes
    return nets

def layout_nets():
    spec = importlib.util.spec_from_file_location("lay", os.path.join(ROOT, "tools", "gen_lochraster_layout.py"))
    g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    parent = {}
    def find(h):
        parent.setdefault(h, h)
        while parent[h] != h:
            parent[h] = parent[parent[h]]; h = parent[h]
        return h
    def union(a, b):
        parent[find(a)] = find(b)
    def cells(a, b):
        (c0, r0), (c1, r1) = a, b
        if c0 == c1:
            return [(c0, r) for r in range(min(r0, r1), max(r0, r1) + 1)]
        return [(c, r0) for c in range(min(c0, c1), max(c0, c1) + 1)]
    for pls in g.NETS.values():
        for pl in pls:
            for a, b in zip(pl, pl[1:]):
                hs = cells(a, b)
                for h in hs:
                    union(h, hs[0])
    union(*g.BRIDGE)
    # Beinchen -> Loch
    pins = {}
    for kind, a, b, lab, _ in g.PARTS:
        pins[(lab, "1")], pins[(lab, "2")] = a, b
    for name, top, _ in g.ICS:
        for i, h in enumerate([(g.CL, top), (g.CL, top + 1), (g.CL, top + 2), (g.CR, top + 2), (g.CR, top + 1), (g.CR, top)], 1):
            pins[(name, str(i))] = h
    for name, cells_ in g.JUMPERS:
        pins[(name, "1")], pins[(name, "2")] = cells_
    for r, p in g.J1.items():
        if p not in g.J1_CUT:
            pins[("J1", str(p))] = (0, r)
    for i, (c, r, _) in enumerate(g.J2, 1):
        pins[("J2", str(i))] = (c, r)
    nets = {}
    for pin, h in pins.items():
        nets.setdefault(find(h), set()).add(pin)
    return nets, pins

def main():
    kn = kicad_nets()
    ln, lpins = layout_nets()
    # 2-polige Bauteile: Beinchen-Reihenfolge im Layout ist willkürlich -> Partition ohne Pin-Nummern vergleichen
    twopin = {ref for ref, _ in lpins if ref[0] in "RC" or ref.startswith("JP")}
    def norm(nodes):
        return frozenset((r, p if r not in twopin else "*") for r, p in nodes)
    def canon(nets):
        return sorted(sorted(norm(n)) for n in nets)
    ks = {frozenset(norm(n)): name for name, n in kn.items()}
    ls = [frozenset(norm(n)) for n in ln.values()]
    ok = True
    for name, nodes in sorted(kn.items()):
        if name.startswith("unconnected-") and not (nodes & set(lpins)):
            print(f"OK     {name:12s} offen, im Layout entfernt (J1-Stift)")
            continue
        hit = frozenset(norm(nodes)) in ls
        ok &= hit
        print(f"{'OK    ' if hit else 'FEHLT '} {name:12s} {sorted(nodes)}")
    for n in ls:
        if n not in ks:
            ok = False
            print("NUR IM LAYOUT:", sorted(n))
    kpins = set().union(*kn.values())
    missing = set(lpins) - kpins
    if missing:
        print("Beinchen im Layout ohne Netz im Schaltplan:", sorted(missing)); ok = False
    print("Ergebnis:", "Schaltplan und Layout stimmen überein" if ok else "ABWEICHUNG")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
