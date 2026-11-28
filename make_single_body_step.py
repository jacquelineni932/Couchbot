# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["cadquery-ocp"]
# ///
"""Export the CouchBot PCB as a STEP file with everything fused into ONE solid body.

Usage (from this folder):
    uv run make_single_body_step.py                      # CouchBot.kicad_pcb -> CouchBot_Encoder.step
    uv run make_single_body_step.py board.kicad_pcb out.step
    uv run make_single_body_step.py assembly.step out.step   # fuse an existing STEP instead

Without uv:  pip install cadquery-ocp  then  python make_single_body_step.py

How it works:
  1. If given a .kicad_pcb, exports a normal multi-body STEP with kicad-cli.
  2. Fuses all solids. Parts that touch the board merge directly.
  3. Parts that float a hair off the board are nudged until they touch, then fused:
       - vertically (SMD parts sit ~0.05-0.09 mm up, the copper pad thickness KiCad leaves out),
       - else along the shortest gap (through-hole pins inside oversize holes, ~0.05 mm),
       - else pushed slightly into the board (parts touching only at an edge/point).
     Every move is <= 0.12 mm and is printed. Fine for enclosure/clearance work,
     not for dimensioning pads or holes - use the normal multi-body STEP for that.
  4. Writes a single-solid STEP.

Only parts that have a 3D model show up. Assign models to footprints in KiCad first.
"""
import os
import shutil
import subprocess
import sys
import tempfile

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Trsf, gp_Vec

try:  # list type name differs between OCP builds
    from OCP.TopTools import TopTools_ListOfShape as ShapeList
except ImportError:
    from OCP.OCP.collections import List_TopoDS_Shape as ShapeList

PART_NAME = "CouchBot Encoder"  # name shown for the body when imported into CAD
HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_CLI_CANDIDATES = [
    "kicad-cli",
    "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
    r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
    r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe",
    r"C:\Program Files\KiCad\8.0\bin\kicad-cli.exe",
]


# ---------- KiCad export ----------
def find_kicad_cli():
    for c in KICAD_CLI_CANDIDATES:
        p = shutil.which(c) or (c if os.path.isfile(c) else None)
        if p:
            return p
    sys.exit("kicad-cli not found. Install KiCad or add kicad-cli to PATH.")


def export_step(pcb, out):
    cmd = [find_kicad_cli(), "pcb", "export", "step", "--subst-models", "--force", "-o", out, pcb]
    print("exporting:", " ".join(cmd))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


# ---------- geometry helpers ----------
def solids(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def volume(s):
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(s, p)
    return p.Mass()


def gap(a, b):
    return BRepExtrema_DistShapeShape(a, b).Value()


def translated(s, vec):
    tr = gp_Trsf()
    tr.SetTranslation(vec)
    return BRepBuilderAPI_Transform(s, tr, True).Shape()


def fuse(items):
    args, tools = ShapeList(), ShapeList()
    args.Append(items[0])
    for s in items[1:]:
        tools.Append(s)
    f = BRepAlgoAPI_Fuse()
    f.SetArguments(args)
    f.SetTools(tools)
    f.SetRunParallel(True)
    f.Build()
    if not f.IsDone():
        sys.exit("OpenCascade fuse failed")
    u = ShapeUpgrade_UnifySameDomain(f.Shape(), True, True, False)
    u.Build()
    return u.Shape()


def snap(main, s):
    """Return (moved solid, description) so that it touches `main`, or (s, None)."""
    g = gap(main, s)
    # 1. straight down / up by the gap
    for dz in (-g, g):
        m = translated(s, gp_Vec(0, 0, dz * 1.02))
        if gap(main, m) < 1e-6:
            return m, f"moved {dz * 1.02:+.3f} mm in Z"
    # 2. along the shortest-gap direction
    d = BRepExtrema_DistShapeShape(main, s)
    v = gp_Vec(d.PointOnShape2(1), d.PointOnShape1(1)).Multiplied(1.05)
    if v.Magnitude() > 1e-9:
        m = translated(s, v)
        if gap(main, m) < 1e-6:
            return m, f"moved {v.Magnitude():.3f} mm sideways"
    return s, None


def fuse_to_single(shape):
    parts = solids(shape)
    print(f"input solids: {len(parts)}")
    res = solids(fuse(parts))

    for _ in range(3):  # snap floating parts and re-fuse
        res.sort(key=volume, reverse=True)
        if len(res) == 1:
            break
        main, rest = res[0], res[1:]
        moved = []
        for s in rest:
            m, how = snap(main, s)
            print(f"  part {volume(s):8.2f} mm^3: {how or 'touching already / not snapped'}")
            moved.append(m)
        res = solids(fuse([main] + moved))
        print(f"  -> {len(res)} solids")

    # parts that touch only at an edge/point: push slightly into the board
    for dz in (0.02, 0.05, 0.1, 0.12):
        if len(res) == 1:
            break
        res.sort(key=volume, reverse=True)
        res = solids(fuse([res[0]] + [translated(s, gp_Vec(0, 0, -dz)) for s in res[1:]]))
        print(f"  pushed leftovers {dz} mm down -> {len(res)} solids")

    if len(res) != 1:
        print(f"WARNING: ended with {len(res)} separate solids; writing them all.")
        return fuse(res)
    return res[0]


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "CouchBot.kicad_pcb")
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "CouchBot_Encoder.step")

    with tempfile.TemporaryDirectory() as tmp:
        if src.lower().endswith(".kicad_pcb"):
            step_in = os.path.join(tmp, "assembly.step")
            export_step(src, step_in)
        else:
            step_in = src

        r = STEPControl_Reader()
        if r.ReadFile(step_in) != IFSelect_RetDone:
            sys.exit(f"could not read {step_in}")
        r.TransferRoots()
        body = fuse_to_single(r.OneShape())

    print(f"result: {len(solids(body))} solid(s), valid: {BRepCheck_Analyzer(body).IsValid()}, "
          f"volume {volume(body):.0f} mm^3")
    Interface_Static.SetCVal_s("write.step.schema", "AP214IS")
    Interface_Static.SetCVal_s("write.step.product.name", PART_NAME)
    w = STEPControl_Writer()
    w.Transfer(body, STEPControl_AsIs)
    if w.Write(dst) != IFSelect_RetDone:
        sys.exit(f"could not write {dst}")
    print("wrote", dst)


if __name__ == "__main__":
    main()
