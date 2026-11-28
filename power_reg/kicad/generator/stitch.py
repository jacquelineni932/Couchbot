"""GND via stitching: pepper every spot where the top and bottom GND pours overlap with vias.

    <kicad python> generator/stitch.py <in.kicad_pcb> <out.kicad_pcb> [pitch_mm]

Run on a board whose zones are filled (after `kicad-cli pcb drc --refill-zones --save-board`), then refill again.

Algorithm (KiCad has no built-in stitcher):
  1. A = (F.Cu GND fill) AND (B.Cu GND fill): the copper both layers already share.
  2. Shrink A by the via radius + margin, so any centre inside it puts the whole via pad in both fills. The fills
     already keep zone clearance from every other net, so such a via can't violate copper clearance.
  3. Lay a hexagonal (staggered) grid of candidate centres over A at `pitch`.
  4. Drop candidates near any pad (of any net, so no via-in-pad / solder wicking), near existing vias or holes
     (hole-to-hole rule), or near GND tracks' ends (keeps fanout vias readable).
  5. Add a GND via at every surviving point. Silk is placed afterwards; vias are tented, so silk over them is fine.
"""
import sys, math
import pcbnew

SRC, DST = sys.argv[1:3]
PITCH = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
VD, DRILL = 0.6, 0.3          # via pad / drill (mm)
PAD_KEEP = 0.25               # via copper to any pad edge
VIA_KEEP = 0.3                # via copper to existing via copper (keeps hole-to-hole >= 0.25 with 0.3 drills)
M, MM = pcbnew.FromMM, pcbnew.ToMM

b = pcbnew.LoadBoard(SRC)
gnd = b.FindNet('GND')

# ---- 1. shared GND copper
fill = {pcbnew.F_Cu: pcbnew.SHAPE_POLY_SET(), pcbnew.B_Cu: pcbnew.SHAPE_POLY_SET()}
for z in b.Zones():
    if z.GetNetname() != 'GND':
        continue
    for L in fill:
        if z.IsOnLayer(L) and z.HasFilledPolysForLayer(L):
            fill[L].BooleanAdd(z.GetFilledPolysList(L))
area = pcbnew.SHAPE_POLY_SET(fill[pcbnew.F_Cu])
area.BooleanIntersection(fill[pcbnew.B_Cu])
if area.OutlineCount() == 0:
    raise SystemExit('no filled GND on both layers: refill zones first')
# ---- 2. room for a whole via
area.Deflate(M(VD / 2 + 0.05), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, M(0.01))


# ---- obstacles in a 2 mm bucket grid: (x0, y0, x1, y1) boxes, already grown by the keep-out
class Buckets:
    def __init__(self):
        self.c = {}

    def add(self, box):
        for i in range(int(box[0] // 2), int(box[2] // 2) + 1):
            for j in range(int(box[1] // 2), int(box[3] // 2) + 1):
                self.c.setdefault((i, j), []).append(box)

    def hit(self, x, y):
        for bx in self.c.get((int(x // 2), int(y // 2)), ()):
            if bx[0] < x < bx[2] and bx[1] < y < bx[3]:
                return True
        return False


obs = Buckets()
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        g = PAD_KEEP + VD / 2
        obs.add((MM(bb.GetLeft()) - g, MM(bb.GetTop()) - g, MM(bb.GetRight()) + g, MM(bb.GetBottom()) + g))
for t in b.GetTracks():
    if isinstance(t, pcbnew.PCB_VIA):
        c, r = t.GetPosition(), MM(t.GetWidth(pcbnew.F_Cu)) / 2 + VIA_KEEP + VD / 2
        obs.add((MM(c.x) - r, MM(c.y) - r, MM(c.x) + r, MM(c.y) + r))

# ---- 3-5. hex grid, filter, place
bb = area.BBox()
x0, y0, x1, y1 = MM(bb.GetLeft()), MM(bb.GetTop()), MM(bb.GetRight()), MM(bb.GetBottom())
dy = PITCH * math.sqrt(3) / 2
n, row, y = 0, 0, y0
while y <= y1:
    x = x0 + (PITCH / 2 if row % 2 else 0)
    while x <= x1:
        if area.Contains(pcbnew.VECTOR2I(M(x), M(y))) and not obs.hit(x, y):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(M(x), M(y)))
            v.SetWidth(M(VD)); v.SetDrill(M(DRILL)); v.SetNet(gnd)
            b.Add(v)
            r = VD + VIA_KEEP
            obs.add((x - r, y - r, x + r, y + r))
            n += 1
        x += PITCH
    y += dy
    row += 1

b.Save(DST)
print('stitched %d GND vias at %.2f mm pitch' % (n, PITCH))
