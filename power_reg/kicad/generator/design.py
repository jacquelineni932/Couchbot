"""CouchBot power board schematic (single sheet).  Run: python3 -I generator/design.py <project_dir>

50 V (12S LiPo) -> 12 V / 18 A with a Vicor PI3526-00-LGIZ + Pulse PA5120.481NLT, 5x XT30 out,
CAN in (JST-GH 2P + 2.54 mm header) -> one DroneCAN JST-GH 4P with 12 V on pin 1, 4x M4 GND holes.
Do not rerun once the schematic has been edited by hand: it overwrites the sheet.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine, symlib
from engine import Sheet

OUT = sys.argv[1]
LIBSYM = os.path.join(OUT, 'power_reg.kicad_sym')
CAN = symlib.from_can
STOCK = symlib.from_stock


def own(name):
    return symlib.from_file(LIBSYM, name, 'power_reg:' + name)


R0603 = 'Resistor_SMD:R_0603_1608Metric'
R0805 = 'Resistor_SMD:R_0805_2012Metric'
R2512 = 'Resistor_SMD:R_2512_6332Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1210 = 'Capacitor_SMD:C_1210_3225Metric'
SMB = 'Diode_SMD:D_SMB'
SMC = 'Diode_SMD:D_SMC'
LED0603 = 'LED_SMD:LED_0603_1608Metric'
TPFP = 'TestPoint:TestPoint_Pad_D2.0mm'
XT30F = 'power_reg:AMASS_XT30UPB-F_1x02_P5.0mm_Vertical'
XT30M = 'power_reg:AMASS_XT30UPB-M_1x02_P5.0mm_Vertical'
WR = '~'

W = Sheet(paper=(841, 594))

# MPNs (put in a hidden "MPN" field so the BOM carries them)
MPN = {
    '2.2uF 100V': 'Murata GRM32ER72A225KA35L',
    '4.7uF 100V': 'TDK C3225X7S2A475K200AB',
    '100nF 100V': 'Murata GRM188R72A104KA35D',
    '22uF 25V': 'Murata GRM32ER71E226KE15L',
    '10uF 25V': 'Murata GRM32DR71E106MA12L',
    '100nF 50V': 'Murata GCM188R71H104KA57D',
    '4.7nF C0G': 'Murata GRM1885C1H472JA01D',
    '220nF': 'Murata GRM188R71E224KA88D',
    '100nF': 'Murata GRM188R71H104KA93D',
    '4.7nF 100V': 'Murata GRM188R72A472KA01D',
}


def vC(ref, val, x, ytop, fp=C1210, top=WR, bot='GND', fields='right'):
    """vertical cap, top pin at (x, ytop)."""
    return W.place('Device:C_Small', ref, val, x, ytop + 2.54, {'1': top, '2': bot}, footprint=fp,
                   src=CAN('Device:C_Small'), fields=fields, extra={'MPN': MPN.get(val, '')})


def vR(ref, val, x, ytop, top=WR, bot=WR, fp=R0603, fields='right', mpn=''):
    return W.place('Device:R_US', ref, val, x, ytop + 3.81, {'1': top, '2': bot}, footprint=fp,
                   src=CAN('Device:R_US'), fields=fields, extra={'MPN': mpn} if mpn else None)


def vDk(ref, val, x, ytop, k=WR, a=WR, fp=SMB, lib='Device:D_Zener', mpn=''):
    """vertical diode, cathode on top at (x, ytop)."""
    src = CAN(lib) if lib in ('Device:D_Schottky', 'Device:LED') else None
    return W.place(lib, ref, val, x, ytop + 3.81, {'1': k, '2': a}, rot=270, footprint=fp, src=src,
                   fields=(2.54, -1.27), extra={'MPN': mpn} if mpn else None)


def vDa(ref, val, x, ytop, a=WR, k=WR, fp=LED0603, lib='Device:LED', mpn=''):
    """vertical diode, anode on top at (x, ytop)."""
    src = CAN(lib) if lib in ('Device:D_Schottky', 'Device:LED') else None
    return W.place(lib, ref, val, x, ytop + 3.81, {'1': k, '2': a}, rot=90, footprint=fp, src=src,
                   fields=(3.81, -1.27), extra={'MPN': mpn} if mpn else None)


def TP(ref, net, x, y):
    """test pad whose pin is wired at (x, y)."""
    return W.place('Connector:TestPoint', ref, net, x, y, {'1': WR}, footprint=TPFP, fields=(1.27, -3.81))


def pflag(x, y):
    X, Y = round(W.ox + x, 3), round(W.oy + y, 3)
    W._own += 1
    W.anchor_pts.add((X, Y))
    W._power('', X, Y, flag=True, owner=('pf', W._own))


def cap_row(refs, val, x0, y, pitch, fp=C1210, bot='GND'):
    """caps hanging off a horizontal rail at y; returns x of the last cap."""
    x = x0
    for r in refs:
        vC(r, val, x, y, fp, bot=bot)
        x += pitch
    return x - pitch


ref_n = {}


def nxt(prefix):
    ref_n[prefix] = ref_n.get(prefix, 0) + 1
    return '%s%d' % (prefix, ref_n[prefix])


# =====================================================================================================
# A. POWER IN (12S LiPo, 36 - 50.4 V) + anti-spark soft start
# =====================================================================================================
W.region(20, 20)
W.box(0, 0, 230, 125, 'A. Power In (12S LiPo, 36-50.4 V) + anti-spark soft start')
CON2 = CAN('Connector_Generic:Conn_01x02')
J1 = W.place('Connector_Generic:Conn_01x02', nxt('J'), 'XT30 IN (12S)', 20.32, 55.88, {'1': 'GND', '2': WR},
             rot=180, footprint=XT30M, src=CON2, fields=(-2.54, -8.89), extra={'MPN': 'Amass XT30UPB-M'})   # male in: mates the battery's female lead
yb = J1['2'][1]
# ---- connector side (before the FET): only a TVS + 100 nF, so plugging in barely sparks
pflag(33.02, yb)
vDk(nxt('D'), 'SMCJ51A', 45.72, yb, a='GND', fp=SMC, mpn='Littelfuse SMCJ51A')
vC(nxt('C'), '100nF 100V', 58.42, yb, C0603)
# ---- high-side P-FET, gate pulled down slowly: Cgd sets dV/dt (~20 V/ms; ~5 ms to 45 V incl. the C39 turn-on delay)
xq = 121.92
Q = W.place('power_reg:FDMS86163P', 'Q1', 'FDMS86163P', xq, yb - 2.54, {'1': WR, '4': WR, '5': WR}, rot=270,
            src=own('FDMS86163P'), footprint='Package_TO_SOT_SMD:TDSON-8-1', fields=(3.81, 6.35),
            extra={'MPN': 'onsemi FDMS86163P'})
W.wire(J1['2'], Q['1'])
W.wire(Q['5'], (215.9, yb))
W.glabel('VBAT', 215.9, yb, 0, 'output')
yg = yb - 25.4                                   # gate node
vR(nxt('R'), '100R', xq, Q['4'][1] - 7.62)       # series gate resistor, bottom pin on G
W.wire((xq, Q['4'][1] - 7.62), (xq, yg))
W.wire((xq - 33.02, yg), (xq + 12.7, yg))
vR(nxt('R'), '100k', xq - 12.7, yg)              # Vgs pull-up (holds the FET off)
W.wire((xq - 12.7, yg + 7.62), (xq - 12.7, yb))
# gate-source cap: at plug-in the source steps 0 -> 50 V and C2 (to the still-0 V drain) against Q1's own small Cgs
# would drag the gate down and turn Q1 fully on (ngspice: 100-350 A, 4-12 V/us). 220 nF holds Vgs ~0 through the edge.
W.wire((xq - 43.18, yg), (xq - 33.02, yg))
vC('C39', '220nF', xq - 43.18, yg, C0603, bot=WR, fields=(2.54, 0))
W.wire((xq - 43.18, yg + 5.08), (xq - 43.18, yb))
vDa(nxt('D'), '12V', xq - 22.86, yg, lib='Device:D_Zener', fp='Diode_SMD:D_SOD-123', mpn='onsemi MMSZ5242BT1G')
W.wire((xq - 22.86, yg + 7.62), (xq - 22.86, yb))
vR(nxt('R'), '330k', xq - 33.02, yg, bot='GND', fp=R0805)   # gate pull-down: turns the FET on
vC(nxt('C'), '4.7nF 100V', xq + 12.7, yg, C0603, bot=WR)   # Miller cap gate-drain: ramp rate
W.wire((xq + 12.7, yg + 5.08), (xq + 12.7, yb))
# ---- VIN-present LED (~1 mA), after the FET
xl = 205.74
vR(nxt('R'), '47k 0805', xl, yb, fp=R0805)
vDa(nxt('D'), 'RED', xl, yb + 7.62, k='GND', mpn='Lite-On LTST-C191KRKT')
TP(nxt('TP'), 'VBAT', 195.58, yb - 7.62)
W.wire((195.58, yb - 7.62), (195.58, yb))
W.note(5.08, 91.44, [
    'Anti-spark soft start (the XT90-S job, done on the board): Q1 is off when the battery is plugged in, so only D1 + C1 charge (no spark).',
    'The 330k pulls the gate down slowly against the 4.7 nF gate-drain cap: VBAT ramps at ~20 V/ms (~5 ms to 45 V), far below the',
    'PI3526 1 V/us limit, with ~0.6 A inrush into CIN. Vgs = 11.7 V at 50.4 V, 8.4 V at 36 V; D2 clamps Vgs to 12 V.',
    'C39 (220 nF G-S) keeps Q1 off during the plug-in edge; without it C2 couples the gate on (sim: 100-350 A, up to 12 V/us).',
    'SMCJ51A: 51 V standoff, clamps below Q1 100 V rating. PI3526 UVLO 27-29 V / OVLO 62-64 V are internal.',
    'Q1 loss: ~0.5 W at 18 A out (4.7 A in), ~0.15 W at 10 A out: give the drain tab a copper pour.'])

# =====================================================================================================
# B. 12 V ZVS BUCK (PI3526-00-LGIZ + PA5120.481NLT)
# =====================================================================================================
W.region(255, 20)
W.box(0, 0, 560, 250, 'B. 12 V ZVS Buck: Vicor PI3526-00-LGIZ + Pulse PA5120.481NLT')
ux, uy = 220.98, 142.24
U1 = W.place('power_reg:PI3526-00-LGIZ', 'U1', 'PI3526-00-LGIZ', ux, uy,
             {'A8': WR, 'F1': WR, 'G1': 'PWRGD', 'K5': WR, 'K4': WR, 'K3': None,
              'K2': WR, 'K1': WR, 'J1': WR, 'H1': WR, 'E1': WR,
              'A14': WR, 'A6': '+12V', 'A2': WR, 'A1': None, 'B1': WR, 'C1': WR, 'A5': WR, 'A4': WR, 'A3': WR,
              'A12': 'GND', 'D1': WR},
             src=own('PI3526-00-LGIZ'), footprint='power_reg:Vicor_LGA-110_10x14mm_PI352x', fields=(-15.24, -24.13),
             extra={'MPN': 'Vicor PI3526-00-LGIZ'})
P = lambda n: U1[n]
ysg = uy + 35.56            # SGND bus (drawn wire, local net)
xsl = ux - 25.4             # left SGND riser
# ---- SGND: TEST1-5 + SYNCI -> riser -> bus; SGND pin -> bus
for n in ('K4', 'K2', 'K1', 'J1', 'H1', 'E1'):
    W.wire(P(n), (xsl, P(n)[1]))
W.wire((xsl, P('K4')[1]), (xsl, ysg))
xbl, xbr = ux - 76.2, ux + 63.5
W.wire((xbl, ysg), (xbr, ysg))
W.wire(P('D1'), (P('D1')[0], ysg))
W.glabel('SGND', xbr, ysg, 0, 'passive')
TP(nxt('TP'), 'SGND', xbl, ysg)
# ---- right side: VSN = VDIFF (unity gain), VSP -> SGND
xr1 = ux + 20.32
W.wire(P('A4'), (xr1, P('A4')[1]), (xr1, P('A3')[1]), P('A3'))
xr2 = ux + 22.86
W.wire(P('A5'), (xr2, P('A5')[1]), (xr2, ysg))
# ---- TRK soft start (220 nF -> ~5 ms), COMP 4.7 nF
x = ux + 30.48
W.wire(P('C1'), (x, P('C1')[1]))
vC(nxt('C'), '220nF', x, P('C1')[1], C0603, bot=WR, fields=(2.54, 0))
W.wire((x, P('C1')[1] + 5.08), (x, ysg))
x = ux + 45.72
W.wire(P('B1'), (x, P('B1')[1]))
vC(nxt('C'), '4.7nF C0G', x, P('B1')[1], C0603, bot=WR, fields=(2.54, 0))
W.wire((x, P('B1')[1] + 5.08), (x, ysg))
# ---- feedback divider 11.1k / 1.00k -> 11.98 V
x = ux + 63.5
W.wire(P('A2'), (x, P('A2')[1]))
vR(nxt('R'), '11.1k 0.1%', x, P('A2')[1] - 7.62, top='+12V', mpn='Susumu RG1608P-1112-B-T5', fields=(2.54, -1.27))
vR(nxt('R'), '1.00k 0.1%', x, P('A2')[1], mpn='Susumu RG1608P-102-B-T5', fields=(2.54, 1.27))
W.wire((x, P('A2')[1] + 7.62), (x, ysg))
# ---- VDR -> 1k -> VDR_F (100 nF to SGND) -> 10k pull-up on PWRGD
yvd = P('K5')[1]
W.wire(P('K5'), (ux - 27.94, yvd))
W.place('Device:R_US', nxt('R'), '1k', ux - 31.75, yvd, {'1': WR, '2': WR}, rot=90, footprint=R0603,
        src=CAN('Device:R_US'), fields='hz')
xf = ux - 50.8
W.wire((ux - 35.56, yvd), (xf, yvd))
vC(nxt('C'), '100nF', ux - 40.64, yvd, C0603, bot=WR, fields=(2.54, 0))
W.wire((ux - 40.64, yvd + 5.08), (ux - 40.64, ysg))
vR(nxt('R'), '10k', xf, yvd, top=WR, bot='PWRGD', fields=(2.54, 0))
TP(nxt('TP'), 'PWRGD', xf - 20.32, yvd + 12.7)
W.glabel('PWRGD', xf - 20.32, yvd + 12.7, 180)
# ---- EN: floats high = on; short the EN test pad to SGND to hold the regulator off (bring-up)
yen = P('F1')[1]
W.wire(P('F1'), (ux - 30.48, yen))
TP(nxt('TP'), 'EN', ux - 30.48, yen)
# ---- VIN: input bank (row 1 bulk on the VBAT rail, row 2 HF caps next to the VIN pins)
yv = 60.96
xvin = ux - 33.02
W.glabel('VBAT', 10.16, yv, 180, 'input')
W.wire((10.16, yv), (xvin, yv), (xvin, P('A8')[1]), P('A8'))
cap_row([nxt('C') for _ in range(6)], '4.7uF 100V', 30.48, yv, 15.24)
cap_row([nxt('C') for _ in range(2)], '100nF 100V', 30.48 + 6 * 15.24, yv, 15.24, fp=C0603)
yv2 = yv + 25.4
W.wire((30.48, yv2), (xvin, yv2))
cap_row([nxt('C') for _ in range(10)], '2.2uF 100V', 30.48, yv2, 15.24)
# ---- VS1 -> L1 -> +12V rail with COUT bank and protection
yo = 50.8
xl1 = ux + 27.94
W.wire(P('A14'), (xl1, P('A14')[1]), (xl1, yo))
W.place('power_reg:PA5120.481NLT', 'L1', 'PA5120.481NLT 480nH', xl1 + 7.62, yo, {'1': WR, '2': WR},
        src=own('PA5120.481NLT'), footprint='power_reg:Pulse_PA5120', fields=(-7.62, -6.35),
        extra={'MPN': 'Pulse PA5120.481NLT'})
x12 = xl1 + 15.24
xend = x12 + 15.24 * 15
W.wire((x12, yo), (xend, yo))
W.pwr('+12V', xend, yo, out=(0, -1))
pflag(x12 + 5.08, yo)
cap_row([nxt('C') for _ in range(10)], '22uF 25V', x12 + 12.7, yo, 15.24)
x = x12 + 12.7 + 15.24 * 10
vDk(nxt('D'), 'SMBJ15A', x, yo, a='GND', mpn='Littelfuse SMBJ15A')
x += 15.24
vR(nxt('R'), '10k', x, yo)
vDa(nxt('D'), 'GREEN', x, yo + 7.62, k='GND', mpn='Lite-On LTST-C191KGKT')
x += 15.24
TP(nxt('TP'), '+12V', x, yo - 7.62)
W.wire((x, yo - 7.62), (x, yo))
# ---- notes (bottom strip of the block)
W.note(5.08, 200.66, [
    'CIN: 10x 2.2 uF 100 V 1210 X7R (datasheet Table 5/6) hugging the VIN row; 6x 4.7 uF 100 V bulk; 2x 100 nF at the VIN corners.',
    '     ~30 uF effective at 50 V. Hot loop CIN -> VIN -> PGND row 12 -> CIN as short as possible (datasheet Fig. 100).',
    'COUT: 10x 22 uF 25 V 1210 X7R right at L1 / SiP VOUT-PGND (~120 uF effective at 12 V). Route R_top from the COUT bank (Kelvin).',
    'VOUT = 0.99 V x (11.1k + 1.00k) / 1.00k = 11.98 V.   TRK 220 nF -> ~5 ms soft start.   EAO, SYNCO: no connect.',
    'SGND: local island, star-tied to PGND inside the SiP. No external SGND-PGND connection.   EN floats high = ON; short TP EN to TP SGND = OFF.',
    'SMBJ15A never conducts below OVP_ABS (14.6-15.7 V). No output Schottky: no motors / inductive loads on the 12 V bus.',
    'L1 pad 3 is a mechanical tab: own copper island, no net.  VDR: <= 2 mA total, every load behind >= 1 k + 100 nF (datasheet).',
    'THERMAL: 18 A only while PCB at VIN/VS1 pins <= 80 C (Fig. 82). 2-layer 0.8 mm: expect ~10-12 A continuous without airflow.'])

# =====================================================================================================
# C. 12 V OUTPUTS (6x XT30)
# =====================================================================================================
W.region(20, 275)
W.box(0, 0, 400, 105, 'C. 12 V Outputs: 5x XT30 (share the 18 A regulator limit, no motors)')
for i in range(5):
    bx = 10.16 + (i % 3) * 132.08
    by = 22.86 + (i // 3) * 45.72
    J = W.place('Connector_Generic:Conn_01x02', nxt('J'), '12V OUT %d' % (i + 1), bx + 10.16, by, {'1': 'GND', '2': WR},
                rot=180, footprint=XT30F, src=CON2, fields=(-2.54, -8.89), extra={'MPN': 'Amass XT30UPB-F'})   # female out: live 12 V is shrouded
    y = J['2'][1]
    xe = J['2'][0] + 66.04
    W.wire(J['2'], (xe, y))
    W.pwr('+12V', xe, y, out=(0, -1))
    vC(nxt('C'), '100nF 50V', J['2'][0] + 27.94, y, C0603)

# =====================================================================================================
# D. CAN -> DroneCAN (12 V)
# =====================================================================================================
W.region(440, 275)
W.box(0, 0, 230, 105, 'D. CAN in -> DroneCAN out (12 V on pin 1, unfused)')
GH2 = STOCK('Connector_Generic_MountingPin:Conn_01x02_MountingPin')
W.place('Connector_Generic_MountingPin:Conn_01x02_MountingPin', nxt('J'), 'CAN IN GH', 20.32, 25.4,
        {'1': 'CANH', '2': 'CANL', 'MP': 'GND'}, rot=0,
        footprint='Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal', src=GH2, fields=(3.81, -6.35),
        extra={'MPN': 'JST SM02B-GHS-TB'})
W.place('Connector_Generic:Conn_01x02', nxt('J'), 'CAN IN 2.54', 20.32, 50.8, {'1': 'CANH', '2': 'CANL'}, rot=0,
        footprint='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', src=CON2, fields=(3.81, -6.35))
GH4 = STOCK('Connector_Generic_MountingPin:Conn_01x04_MountingPin')
JD = W.place('Connector_Generic_MountingPin:Conn_01x04_MountingPin', nxt('J'), 'DroneCAN JST-GH 4P', 190.5, 38.1,
             {'1': WR, '2': 'CANH', '3': 'CANL', '4': 'GND', 'MP': 'GND'}, rot=0,
             footprint='Connector_JST:JST_GH_SM04B-GHS-TB_1x04-1MP_P1.25mm_Horizontal', src=GH4,
             fields=(3.81, -10.16), extra={'MPN': 'JST SM04B-GHS-TB'})
yp = JD['1'][1]
W.wire(JD['1'], (JD['1'][0] - 30.48, yp))
W.pwr('+12V', JD['1'][0] - 30.48, yp, out=(0, -1))
W.note(5.08, 75.0, ['DroneCAN pinout (same as the CouchBot module board): 1 = +12V (unfused), 2 = CANH, 3 = CANL, 4 = GND.',
                    'The 2-pin CAN inputs carry no ground: the CAN source must share GND through the battery return.',
                    'Pass-through only: no termination (the bus ends terminate) and no ESD (the nodes carry it).',
                    'No PTC: a shorted cable can draw up to the 20 A regulator limit (GH contacts ~1 A).'])

# =====================================================================================================
# E. MECHANICAL
# =====================================================================================================
W.region(710, 275)
W.box(0, 0, 105, 105, 'E. Mounting (4x M4, GND)')
for i in range(4):
    W.place('Mechanical:MountingHole_Pad', 'H%d' % (i + 1), 'M4', 15.24 + i * 22.86, 30.48, {'1': 'GND'},
            footprint='MountingHole:MountingHole_4.3mm_M4_Pad_Via', fields=(2.54, -8.89))
W.note(5.08, 60.96, ['All four holes on GND (= battery -, PGND).'])
W.flag('GND', 15.24, 78.74)

# =====================================================================================================
# F. 12 V FAN HEADER
# =====================================================================================================
W.region(710, 395)
W.box(0, 0, 105, 60, 'F. 12 V Fan (2.54 mm 1x2)')
JF = W.place('Connector_Generic:Conn_01x02', nxt('J'), 'FAN 12V', 20.32, 25.4, {'1': WR, '2': 'GND'}, rot=180,
             footprint='Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', src=CON2, fields=(-2.54, -8.89))
yf = JF['1'][1]
W.wire(JF['1'], (JF['1'][0] + 30.48, yf))
W.pwr('+12V', JF['1'][0] + 30.48, yf, out=(0, -1))
W.note(5.08, 45.72, ['Pin 1 = +12V (unfused), pin 2 = GND. Mark "+" on silk.'])

# =====================================================================================================
LABEL = {'J1': 'BATT IN', 'J2': 'OUT1', 'J3': 'OUT2', 'J4': 'OUT3', 'J5': 'OUT4',
         'J6': 'OUT5', 'J7': 'CAN GH', 'J8': 'CAN H L', 'J9': 'DroneCAN', 'J10': 'FAN 12V', 'TP1': 'VBAT', 'TP2': 'SGND', 'TP3': 'PGOOD', 'TP4': 'EN',
         'TP5': '+12V', 'D3': 'BATT ON', 'D5': '12V ON',
         'D1': 'TVS', 'D4': 'TVS', 'Q1': 'SOFT START', 'U1': 'PI3526', 'L1': '480nH'}
for node, ref in W.syms:
    if ref in LABEL:
        at_ = next(n for n in node if isinstance(n, list) and n and n[0] == 'at')
        node.append(engine.prop('Label', LABEL[ref], at_[1], at_[2], hide=True))
engine.number_power(W)
ov = W.overlaps()
outs = W.outside()
for o in ov:
    print('OVERLAP', o)
for o in outs:
    print('OUTSIDE', o)
engine.write(os.path.join(OUT, 'power_reg.kicad_sch'),
             W.tree('CouchBot power board: 50 V -> 12 V, 5x XT30, DroneCAN', 'PI3526-00-LGIZ + PA5120.481NLT'))
print('wrote power_reg.kicad_sch; overlaps=%d outside=%d' % (len(ov), len(outs)))
