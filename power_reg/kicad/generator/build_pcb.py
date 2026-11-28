"""Build power_reg.kicad_pcb from the schematic netlist: placement, pours, routing, outline.

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9
  kicad-cli sch export netlist --format kicadxml -o /tmp/n.xml power_reg.kicad_sch
  $KPY -I generator/build_pcb.py /tmp/n.xml power_reg.kicad_pcb

OSH Park 2-layer, 2 oz, 0.8 mm. Power stage follows PI352x datasheet Fig. 100, mirrored left-right:
inductor on top with the SiP under its VS1 end, VIN fed from the right (input + soft start), two input-cap rows
straddling a VIN strip and two output-cap rows straddling a VOUT strip on the left, PGND shared between them.
The six XT30 outputs are grouped on the left edge. Bottom layer is an (almost) unbroken GND plane.
Overwrites the board: don't rerun after hand edits.
"""
import sys, os, math, xml.etree.ElementTree as ET
import pcbnew

NETLIST, BOARD = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STOCK = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'
mm = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(mm(x), mm(y))
F, B = pcbnew.F_Cu, pcbnew.B_Cu

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.SetBoardThickness(mm(0.8))
ds.m_MinClearance = mm(0.15)
ds.m_TrackMinWidth = mm(0.15)
ds.m_ViasMinSize = mm(0.5)
ds.m_MinThroughDrill = mm(0.25)
ds.m_ViasMinAnnularWidth = mm(0.125)
ds.m_HoleToHoleMin = mm(0.25)
ds.m_CopperEdgeClearance = mm(0.3)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(mm(0.2))
nc.SetTrackWidth(mm(0.25))
nc.SetViaDiameter(mm(0.6))
nc.SetViaDrill(mm(0.3))

# ---------------------------------------------------------------- netlist -> footprints
root = ET.parse(NETLIST).getroot()
NETS = {}
pin_net = {}
for n in root.find('nets'):
    name = n.get('name')
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    NETS[name] = ni
    for node in n:
        pin_net[(node.get('ref'), node.get('pin'))] = ni
comps = {}
for c in root.find('components'):
    ts = c.find('tstamps')
    comps[c.get('ref')] = (c.findtext('value'), c.findtext('footprint'), ts.text.strip() if ts is not None and ts.text else '')
    FIELDS = globals().setdefault('FIELDS', {})
    fl = c.find('fields')
    FIELDS[c.get('ref')] = {f.get('name'): (f.text or '') for f in fl} if fl is not None else {}


def net(ref, pin):
    return pin_net[(ref, pin)].GetNetname()


def load_fp(fpid):
    lib, name = fpid.split(':', 1)
    path = os.path.join(HERE, 'power_reg.pretty') if lib == 'power_reg' else os.path.join(STOCK, lib + '.pretty')
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit('cannot load footprint %s' % fpid)
    fp.SetFPIDAsString(fpid)
    return fp


fps = {}
for ref, (val, fpid, uuid) in comps.items():
    fp = load_fp(fpid)
    board.Add(fp)
    fp.SetReference(ref)
    fp.SetValue(val)
    if uuid:
        fp.SetPath(pcbnew.KIID_PATH('/' + uuid))
    fp.SetSheetname('/')
    fp.SetSheetfile('power_reg.kicad_sch')
    fp.SetExcludedFromBOM(False)
    fp.SetLibDescription('') if hasattr(fp, 'SetLibDescription') else None
    for fld in fp.GetFields():
        if fld.GetName() == 'Description':
            fld.SetText('')
    for k, v in FIELDS.get(ref, {}).items():
        if k in ('MPN',) and v:
            fp.SetField(k, v)
            for fld in fp.GetFields():
                if fld.GetName() == k:
                    fld.SetVisible(False); fld.SetLayer(pcbnew.F_Fab)
    lab = FIELDS.get(ref, {}).get('Label', '')
    if lab:                                         # functional name on silk, refdes on the fab drawing
        fl = pcbnew.PCB_FIELD(fp, pcbnew.FIELD_T_USER, 'Label')
        fp.Add(fl)
        fl.SetText(lab); fl.SetVisible(True); fl.SetLayer(pcbnew.F_SilkS); fl.SetKeepUpright(True)
        fl.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); fl.SetTextThickness(mm(0.127))
        fl.SetPosition(fp.Reference().GetPosition())
        fp.Reference().SetLayer(pcbnew.F_Fab)
    elif ref[0] in 'CRH' and not ref.startswith('CAN'):
        fp.Reference().SetLayer(pcbnew.F_Fab)       # dense passives / holes: refdes on the fab drawing only
    for p in fp.Pads():
        ni = pin_net.get((ref, p.GetNumber()))
        if ni is not None:
            p.SetNet(ni)
    if ref.startswith('H'):            # mounting-hole via ring pads share number 1
        for p in fp.Pads():
            p.SetNet(NETS['GND'])
    fps[ref] = fp
    fp.SetPosition(V(-50, -50))

# ---------------------------------------------------------------- helpers
DIRS = {'left': (-1, 0), 'right': (1, 0), 'up': (0, -1), 'down': (0, 1)}


def at(ref, x, y, rot=0):
    fp = fps[ref]
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(V(x, y))


def pad(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num:
            return p
    raise KeyError((ref, num))


def P(ref, num):
    q = pad(ref, num).GetPosition()
    return pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)


def put(ref, pnum, x, y, pad_dir):
    """place a 2-terminal part so pad `pnum` lands on (x, y), pointing `pad_dir` away from the part centre."""
    want = DIRS[pad_dir]
    for rot in (0, 90, 180, 270):
        at(ref, 0, 0, rot)
        px, py = P(ref, pnum)
        s = max(abs(px), abs(py), 1e-9)
        if (round(px / s), round(py / s)) == want:
            at(ref, x - px, y - py, rot)
            return
    raise RuntimeError('no orientation for %s pad %s %s' % (ref, pnum, pad_dir))


def track(netname, pts, w=0.25, layer=F):
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(layer)
        t.SetNet(NETS[netname])
        board.Add(t)


def via(netname, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(drill))
    v.SetNet(NETS[netname])
    board.Add(v)


def zone(netname, poly, layer=F, prio=0, thermal_tht=True, name=None):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(NETS[netname])
    o = z.Outline()
    o.NewOutline()
    for x, y in poly:
        o.Append(mm(x), mm(y))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.25))
    z.SetMinThickness(mm(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL if thermal_tht else pcbnew.ZONE_CONNECTION_FULL)
    z.SetThermalReliefGap(mm(0.5))
    z.SetThermalReliefSpokeWidth(mm(1.6))          # fat spokes: XT30 / M4 pads carry real current
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if name:
        z.SetZoneName(name)
    board.Add(z)
    return z


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def gvia(ref, num, dx=0.0, dy=0.0):
    """GND via next to a pad (offset from the pad centre)."""
    x, y = P(ref, num)
    via('GND', x + dx, y + dy)


# =====================================================================================================
# board outline: W x H, M4 holes in the corners
# =====================================================================================================
W, H = 75.0, 50.0
for i, (x, y) in enumerate([(5, 5), (W - 5, 5), (5, H - 5), (W - 5, H - 5)]):
    at('H%d' % (i + 1), x, y)
edge = pcbnew.PCB_SHAPE(board)
edge.SetShape(pcbnew.SHAPE_T_RECT)
edge.SetStart(V(0, 0)); edge.SetEnd(V(W, H))
edge.SetCornerRadius(mm(3.0))
edge.SetLayer(pcbnew.Edge_Cuts); edge.SetWidth(mm(0.1))
board.Add(edge)

# =====================================================================================================
# power stage (Fig. 100, mirrored): L1 top, U1 under L1's VS1 pad, CIN rows left of U1, COUT rows left of L1
# =====================================================================================================
LX, LY = 38.5, 8.4                            # L1 just right of the COUT block, which clears H1
at('L1', LX, LY, 180)                         # pads 1/2 now on the bottom edge; pad 1 (VS1) on the right
l1 = P('L1', '1'); l2 = P('L1', '2')
UX, UY = l1[0], 23.8
at('U1', UX, UY, 180)                         # row 14 (VS1) on top, signal rows at the bottom, col A on the right
ys1 = P('U1', 'A14')[1]; y12 = P('U1', 'A12')[1]; yvin = P('U1', 'A9')[1]
ulft = P('U1', 'K9')[0] - 0.275; urgt = P('U1', 'A9')[0] + 0.275

# input caps: two rows of 8 (1210) left of U1, VBAT strip between them at the VIN-row height
CIN = ['C%d' % i for i in range(14, 24)] + ['C%d' % i for i in range(6, 12)]   # 2.2 uF x10, 4.7 uF x6
pitch = 3.45
xs = [ulft - 3.9 - i * pitch for i in range(8)]
gap = 1.3                                     # half-height of the VBAT strip between the rows' VBAT pads
for i, x in enumerate(xs):
    put(CIN[i], '1', x, yvin - gap, 'down')           # upper row: VBAT pad down (to the strip), GND up
    put(CIN[8 + i], '1', x, yvin + gap, 'up')         # lower row: VBAT pad up, GND down
# HF 100 nF at the two VIN-row corners of U1
put('C12', '1', ulft - 1.4, yvin - 1.6, 'down')
put('C13', '1', urgt + 1.4, yvin - 1.6, 'down')

# output caps: two rows of 5 (22 uF 1210) left of L1, +12V strip between them
COUT = ['C%d' % i for i in range(24, 34)]
for r in CIN + COUT:                            # 26 identical bulk caps: no fab text clutter
    fps[r].Reference().SetVisible(False); fps[r].Value().SetVisible(False)
ymid = 7.6
xo = [l2[0] - 7.6 - i * pitch for i in range(5)]
for i, x in enumerate(xo):
    put(COUT[i], '2', x, ymid - 1.3, 'down')         # GND pads face each other across a GND via strip,
    put(COUT[5 + i], '2', x, ymid + 1.3, 'up')       # +12V pads face out: the lower one opens straight onto L1 pad 2

# =====================================================================================================
# input: J1 (XT30 in) at the right edge, Q1 soft start between J1 and U1
# =====================================================================================================
qx = urgt + 7.6
at('Q1', qx, yvin, 180)                       # drain tab left (toward U1); S pins 1-3 + gate (pin 4, top) right
qs = P('Q1', '2'); qg = P('Q1', '4'); qd = P('Q1', '5')
ysrc = (P('Q1', '1')[1] + P('Q1', '3')[1]) / 2
jx = W - 6.5
at('J1', jx, 0, 90)
at('J1', jx, ysrc - P('J1', '2')[1], 90)      # J1 pin 2 (+) level with Q1's source pins, pin 1 (GND) below
j2 = P('J1', '2'); j1 = P('J1', '1')
xleg = qs[0] - 0.6                            # VBAT_RAW leg: from the source pins down to the TVS cathode
D1Y = j1[1] + 6.8
at('D1', xleg + 3.4, D1Y, 0)
if P('D1', '1')[0] > P('D1', '2')[0]:
    at('D1', xleg + 3.4, D1Y, 180)            # cathode (pad 1) on the left, in the leg
put('C1', '1', W - 1.9, ysrc + 0.0, 'up')     # 100 nF 100 V right of J1, GND pad down (+ via)
# gate network above Q1 / J1: node row at gy; C2 + R1 hang down, R3 + R2 go up, D2 to the right
put('R1', '2', qg[0], qg[1] - 1.6, 'down')
gy = P('R1', '1')[1]
put('C2', '1', qg[0] - 4.6, gy, 'up')         # Miller cap, pad 2 (VBAT) down toward the drain
put('R3', '1', qg[0] - 2.3, gy, 'down')       # 330k, pad 2 (GND) up
put('R2', '1', qg[0] + 2.3, gy, 'down')       # 100k, pad 2 (VBAT_RAW) up
put('D2', '2', qg[0] + 4.6, gy, 'left')       # 12 V zener horizontal: anode on the node, cathode right
put('C39', '1', qg[0], gy - 1.7, 'down')      # 220 nF gate-source: above R1, pad 1 tied down to the node, pad 2 (VBAT_RAW) up
# VBAT LED + test pads
put('R4', '1', qd[0] - 1.2, yvin + 4.2, 'up')
put('D3', '2', P('R4', '2')[0], P('R4', '2')[1] + 1.6, 'up')
at('TP1', urgt + 2.4, yvin + 0.75)

# =====================================================================================================
# U1 small-signal parts below the SiP (SGND island); PWRGD and VDR run on B.Cu so the island stays whole
# =====================================================================================================
b1, c1, f1, g1 = (P('U1', n) for n in ('B1', 'C1', 'F1', 'G1'))
a2, a5, a6, k5 = (P('U1', n) for n in ('A2', 'A5', 'A6', 'K5'))
ybot = b1[1] + 0.275
xr = urgt + 2.6
put('R5', '1', xr, a6[1], 'up')               # +12V pad level with A6 (VOUT), EAIN pad down
put('R6', '1', xr, a2[1], 'up')               # EAIN pad level with A2, SGND pad down
put('C3', '1', c1[0], ybot + 1.7, 'up')       # TRK 220 nF under C1
put('C4', '1', b1[0], ybot + 4.9, 'up')       # COMP 4.7 nF under B1, below C3
at('TP4', f1[0] - 3.4, ybot + 4.6)            # EN
at('TP2', xr - 0.6, ybot + 6.2)               # SGND
xv = ulft - 3.4                               # VDR / PWRGD cluster left of the SiP's bottom
put('R7', '2', xv, ybot + 3.4, 'down')        # VDR pad (via from B.Cu) at the bottom, VDR_F up
vdrf = P('R7', '1')
put('R8', '1', xv - 2.0, vdrf[1], 'up')       # 10k: VDR_F top, PWRGD bottom
put('C5', '1', xv + 1.7, vdrf[1], 'left')     # 100 nF: VDR_F left, SGND right
at('TP3', xv - 4.6, ybot + 3.6)               # PWRGD, left of R8 (clear of the XT30 row below)

# =====================================================================================================
# helpers: place a part by its courtyard edges
# =====================================================================================================
def cyd(ref):
    f = fps[ref]
    cy = f.GetCourtyard(pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False, False)
    return pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())


def place_cy(ref, rot, left=None, top=None, right=None, bottom=None, cx=None, cy=None):
    at(ref, 0, 0, rot)
    x0, y0, x1, y1 = cyd(ref)
    dx = (left - x0) if left is not None else (right - x1) if right is not None else (cx - (x0 + x1) / 2)
    dy = (top - y0) if top is not None else (bottom - y1) if bottom is not None else (cy - (y0 + y1) / 2)
    at(ref, dx, dy, rot)


# =====================================================================================================
# XT30 outputs: 5 upright (+12V pin up, GND down) in a row on the bottom edge between H3 and the
# bottom-right cluster; each one's 100 nF sits in the gap to its right, level with the +12V pin
# =====================================================================================================
OUTS = ['J2', 'J3', 'J4', 'J5', 'J6']
LOC = ['C34', 'C35', 'C36', 'C37', 'C38']
XP, XL = 8.0, 10.0                             # pitch (6.3 mm body + 0603 gap), left edge (clear of H3)
for i, j in enumerate(OUTS):
    rot = 90
    at(j, 0, 0, rot)
    if P(j, '2')[1] > P(j, '1')[1]:
        rot = 270
    place_cy(j, rot, left=XL + i * XP, bottom=H - 0.6)
    put(LOC[i], '1', cyd(j)[2] + 0.85, P(j, '2')[1] - 0.4, 'up')
    for t in [t for t in fps[j].GraphicalItems() if isinstance(t, pcbnew.PCB_TEXT) and t.GetText() == '-']:
        fps[j].Remove(t)                       # '-' would sit off the bottom edge; XT30 is keyed and '+' stays
    lab = fps[j].GetField('Label')             # OUTn reads up the gap to the right of its connector, under its cap
    lab.SetTextAngleDegrees(90)
    lab.SetPosition(V(cyd(j)[2] + 0.85, H - 4.0))
title = pcbnew.PCB_TEXT(board)                 # one title for the row
title.SetText('12V OUTPUTS'); title.SetLayer(pcbnew.F_SilkS)
title.SetTextSize(V(0.8, 0.8)); title.SetTextThickness(mm(0.127))
title.SetPosition(V((cyd('J2')[0] + cyd('J3')[2]) / 2, cyd('J2')[1] - 2.4))
board.Add(title)
yplus = P('J2', '2')[1]                        # +12V pin row
xrow = cyd(OUTS[-1])[2] + 1.7                  # right end of the output row (after the last cap)

# =====================================================================================================
# bottom-right: +12V TVS, 12V LED, +12V test pad, fan header (between the output row and H4)
# =====================================================================================================
at('D4', 0, 0, 90)
place_cy('D4', 90 if P('D4', '1')[1] < P('D4', '2')[1] else 270, left=xrow + 0.3, bottom=H - 0.6)   # cathode up
place_cy('J10', 90, left=cyd('D4')[2] + 0.4, bottom=H - 0.5)          # fan header, pins side by side
# 12V LED + test pad: in the +12V strip down the left edge, between H1 and H3
at('TP5', 4.8, 14.6)
put('R9', '1', 4.8, 19.4, 'up')
put('D5', '2', 4.8, P('R9', '2')[1] + 1.6, 'up')

# =====================================================================================================
# CAN: DroneCAN GH-4P + CAN-in GH-2P on the top edge between L1 and H2 (openings to the edge);
# 2.54 mm CAN header, ESD and termination in a row under them
# =====================================================================================================
xcan = cyd('L1')[2] + 0.4
place_cy('J9', 180, left=xcan, top=0.3)
place_cy('J7', 180, left=cyd('J9')[2] + 0.3, top=0.3)
ysig = max(P('J9', n)[1] for n in '1234')
yvia = ysig + 1.45                             # vias just under the GH signal pads
yh, yl = yvia + 0.75, yvia + 1.55              # CANH bus (top), CANL bus (B.Cu)
place_cy('J8', 90, left=xcan + 0.2, top=yl + 0.75)

# =====================================================================================================
# zones (top): GND everywhere (prio 0), power nets above it; bottom: GND plane
# =====================================================================================================
VB_RAW = net('Q1', '1')
zone('GND', rect(0.3, 0.3, W - 0.3, H - 0.3), F, 0, name='GND top')
zone('GND', rect(0.3, 0.3, W - 0.3, H - 0.3), B, 0, name='GND bottom')
zone(net('U1', 'A14'), rect(ulft - 0.1, l1[1] - 1.4, urgt + 0.1, ys1 + 0.45), F, 9, False, 'VS1')
cin_l = xs[-1] - 1.4
zone('VBAT', [(cin_l, yvin - 2.2), (ulft, yvin - 2.2), (ulft, y12 + 0.6), (qd[0] + 2.35, y12 + 0.6),
              (qd[0] + 2.35, yvin + 2.4), (urgt + 0.6, yvin + 2.4), (urgt + 0.6, yvin + 1.05),
              (ulft, yvin + 1.05), (ulft, yvin + 2.2), (cin_l, yvin + 2.2)], F, 8, False, 'VBAT')
zone(VB_RAW, [(qs[0] - 0.7, ysrc - 2.4), (W - 0.8, ysrc - 2.4), (W - 0.8, ysrc + 1.6),
              (j2[0] - 1.6, ysrc + 1.6), (j2[0] - 1.6, ysrc + 2.4), (xleg + 1.5, ysrc + 2.4),
              (xleg + 1.5, D1Y + 1.5), (xleg - 1.6, D1Y + 1.5), (xleg - 1.6, ysrc + 2.4), (qs[0] - 0.7, ysrc + 2.4)],
     F, 8, True, 'VBAT_RAW')
x12r = l2[0] + 2.2
xL = xo[-1] - 1.6
pu = min(P(c, '1')[1] for c in COUT[:5])       # upper row +12V pads (top)
pl = P(COUT[5], '1')[1]                         # lower row +12V pads (bottom)
cin_gv = P(CIN[0], '2')[1] - 1.1                # CIN upper-row GND vias
xcol = xo[0] + 1.35 + 0.35                      # column between the COUT block and L1 pad 2
P12 = [rect(xL, 0.5, x12r, pu + 0.9),                          # top band over the upper row's +12V pads
       rect(xcol, 0.5, x12r, cin_gv - 0.9),                    # down past the COUT block to L1 pad 2
       rect(0.3, pl - 0.9, x12r, cin_gv - 0.9),                # main run: L1 pad 2 -> lower row -> left edge
       rect(0.3, 9.9, 9.3, 40.3),                              # down the left edge
       rect(0.3, 28.4, xv - 6.7, yplus + 2.0),                 # under the CIN rows to the output row
       rect(XL - 0.2, yplus - 1.6, 64.6, yplus + 2.0)]         # along the +12V pins to the bottom-right cluster
u12 = pcbnew.SHAPE_POLY_SET()
for poly in P12:                                # one merged outline: no seams between pieces
    o = pcbnew.SHAPE_POLY_SET(); o.NewOutline()
    for x, y in poly:
        o.Append(mm(x), mm(y))
    u12.BooleanAdd(o)
u12.Simplify()
z12 = zone('+12V', P12[0], F, 3, False, '+12V')
z12.SetOutline(u12)
yb1 = b1[1]
sg = net('U1', 'D1')
zone(sg, [(P('U1', 'E3')[0] - 0.5, P('U1', 'E3')[1] - 0.5), (P('U1', 'B3')[0] - 0.5, P('U1', 'B3')[1] - 0.5),
          (P('U1', 'B4')[0] - 0.5, P('U1', 'B4')[1] - 0.5), (P('U1', 'B4')[0] + 0.5, P('U1', 'B4')[1] - 0.5),
          (P('U1', 'B4')[0] + 0.5, yb1 - 0.3), (xr + 1.4, yb1 - 0.3), (xr + 1.4, ybot + 7.6),
          (xv - 0.9, ybot + 7.6), (xv - 0.9, yb1 - 0.3), (P('U1', 'E3')[0] - 0.5, yb1 - 0.3)], F, 9, False, 'SGND')

# =====================================================================================================
# vias: PGND in the SiP's pads (to the bottom plane), and every top GND pad sitting off the GND pour
# =====================================================================================================
for c in 'FGHJ':
    for r in (2, 3, 4, 5, 6):
        x, y = P('U1', '%s%d' % (c, r)); via('GND', x, y, 0.5, 0.25)
for c in 'ABCDEFGHJK':
    x, y = P('U1', '%s12' % c); via('GND', x, y, 0.5, 0.25)
for c in 'CDE':
    x, y = P('U1', '%s6' % c); via('GND', x, y, 0.5, 0.25)
for r in CIN[:8]:
    gvia(r, '2', 0, -1.1)
for r in CIN[8:]:
    gvia(r, '2', 0, 1.1)
for x in xo:                                    # COUT GND strip: a via per column between the facing GND pads
    via('GND', x, ymid)
for c in LOC:
    gvia(c, '2', 0, 1.0)
gvia('C12', '2', 0, -1.0); gvia('C13', '2', 0, -1.0)

# =====================================================================================================
# tracks
# =====================================================================================================
# --- U1: VSN = VDIFF; VSP -> SGND (B.Cu); TEST/SYNCI on the left edge -> SGND
a3, a4, b6 = (P('U1', n) for n in ('A3', 'A4', 'B6'))
track(net('U1', 'A3'), [a4, a3])
via(sg, a5[0], a5[1], 0.5, 0.25)
xsp = urgt + 1.2
track(sg, [a5, (xsp, a5[1]), (xsp, ybot + 1.6)], 0.25, B)
via(sg, xsp, ybot + 1.6)
xk = ulft - 0.55
for n in ('K4', 'K2', 'K1'):
    p = P('U1', n); track(sg, [p, (xk, p[1])])
track(sg, [(xk, P('U1', 'K4')[1]), (xk, P('U1', 'K1')[1])])
# --- feedback divider + VOUT pin; +12V reaches it on B.Cu from the +12V strip
track('+12V', [b6, a6, P('R5', '1')])
track(net('U1', 'A2'), [a2, P('R6', '1')])
track(net('U1', 'A2'), [P('R5', '2'), P('R6', '1')])
xs12 = xr + 1.5
via('+12V', xs12, a6[1])
track('+12V', [P('R5', '1'), (xs12, a6[1])])
track('+12V', [(xs12, a6[1]), (xs12, yplus + 0.4)], 0.4, B)
via('+12V', xs12, yplus + 0.4)
# --- COMP / TRK / EN
track(net('U1', 'B1'), [b1, P('C4', '1')])
track(net('U1', 'C1'), [c1, P('C3', '1')])
en = net('U1', 'F1')
track(en, [f1, (f1[0], ybot + 1.6), (P('TP4', '1')[0], ybot + 1.6), P('TP4', '1')])
# --- PWRGD (B.Cu): G1 -> TP3 / R8 ; VDR (B.Cu): K5 -> R7
pg = net('U1', 'G1')
via(pg, g1[0], g1[1], 0.5, 0.25)
ypg = ybot + 5.6
track(pg, [g1, (g1[0], ypg), (P('R8', '2')[0], ypg)], 0.25, B)
via(pg, P('R8', '2')[0], ypg)
track(pg, [P('R8', '2'), (P('R8', '2')[0], ypg)])
track(pg, [P('R8', '2'), P('TP3', '1')])
vdr = net('U1', 'K5')
via(vdr, k5[0], k5[1], 0.5, 0.25)
r7v = P('R7', '2')
track(vdr, [k5, (ulft - 2.0, k5[1]), (ulft - 2.0, r7v[1]), r7v], 0.25, B)
via(vdr, r7v[0], r7v[1], 0.5, 0.25)
vf = net('R7', '1')
track(vf, [P('R8', '1'), vdrf, P('C5', '1')])

# --- soft start
gnode = net('R1', '1')
track(net('Q1', '4'), [qg, P('R1', '2')])
track(gnode, [P('C2', '1'), P('D2', '2')])
track(gnode, [P('C39', '1'), (P('C39', '1')[0], gy)])
track('VBAT', [P('C2', '2'), (P('C2', '2')[0], y12 + 1.2)], 0.3)
yr = P('R2', '2')[1] - 1.2
track(VB_RAW, [P('R2', '2'), (P('R2', '2')[0], yr), (P('D2', '1')[0] + 1.4, yr)], 0.3)
track(VB_RAW, [P('C39', '2'), (P('C39', '2')[0], yr), (P('R2', '2')[0], yr)], 0.3)
xdk = P('D2', '1')[0] + 1.4
track(VB_RAW, [P('D2', '1'), (xdk, P('D2', '1')[1])], 0.3)
track(VB_RAW, [(xdk, yr), (xdk, ysrc - 1.6)], 0.3)
gvia('R3', '2', 0, -1.1); track('GND', [P('R3', '2'), (P('R3', '2')[0], P('R3', '2')[1] - 1.1)])
track('VBAT', [P('R4', '1'), (P('R4', '1')[0], yvin + 1.6)], 0.3)
track(net('R4', '2'), [P('R4', '2'), P('D3', '2')])
gvia('D3', '1', 0, 1.0); track('GND', [P('D3', '1'), (P('D3', '1')[0], P('D3', '1')[1] + 1.0)])
gvia('C1', '2', 0, 1.1); track('GND', [P('C1', '2'), (P('C1', '2')[0], P('C1', '2')[1] + 1.1)])

# --- +12V area parts
track(net('R9', '2'), [P('R9', '2'), P('D5', '2')])
gvia('D5', '1', 0, 1.0); track('GND', [P('D5', '1'), (P('D5', '1')[0], P('D5', '1')[1] + 1.0)])
gvia('D4', '2', 0.7, 0.9); gvia('D4', '2', -0.7, 0.9)
fp1 = P('J10', '1'); fp2 = P('J10', '2')
track('+12V', [fp1, (fp1[0], yplus + 1.0)], 0.6)                 # fan +12V up into the band
via('GND', fp2[0], fp2[1] - 1.6); track('GND', [fp2, (fp2[0], fp2[1] - 1.6)])

# --- DroneCAN +12V: B.Cu along the top edge from a via in the +12V top band
d1 = P('J9', '1')
xv12 = xcol + 0.7
via('+12V', xv12, 1.6)
track('+12V', [(xv12, 1.6), (xv12, 1.0), (d1[0], 1.0), (d1[0], yvia)], 0.5, B)
via('+12V', d1[0], yvia)
track('+12V', [d1, (d1[0], yvia)], 0.5)

# --- CAN: CANH bus on top at yh, CANL bus on B.Cu at yl; GH pads drop to vias just under them
d = {n: P('J9', n) for n in '1234'}
c7 = {n: P('J7', n) for n in '12'}
g4 = d['4']
via('GND', g4[0], yvia); track('GND', [g4, (g4[0], yvia)])
for p_ in (d['3'], c7['2']):
    via('CANL', p_[0], yvia); track('CANL', [p_, (p_[0], yvia)])
    track('CANL', [(p_[0], yvia), (p_[0], yl)], 0.25, B)
hx = [d['2'][0], c7['1'][0], P('J8', '1')[0]]
for p_ in (d['2'], c7['1']):
    track('CANH', [p_, (p_[0], yh)])
track('CANH', [(min(hx), yh), (max(hx), yh)])
track('CANH', [P('J8', '1'), (P('J8', '1')[0], yh)])
lx = [d['3'][0], c7['2'][0], P('J8', '2')[0]]
track('CANL', [(min(lx), yl), (max(lx), yl)], 0.25, B)
track('CANL', [P('J8', '2'), (P('J8', '2')[0], yl)], 0.25, B)

# =====================================================================================================
# save (zones are filled by: kicad-cli pcb drc --refill-zones --save-board)
# =====================================================================================================
board.Save(BOARD)
print('saved', BOARD)
