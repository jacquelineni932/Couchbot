"""Project library for the 50 V -> 12 V power board.

    python3 -I generator/libs.py

Writes:
  power_reg.kicad_sym                       PI3526-00-LGIZ symbol (+ PA5120.481NLT inductor)
  power_reg.pretty/Vicor_LGA-110_10x14mm_PI352x.kicad_mod
  power_reg.pretty/Pulse_PA5120.kicad_mod   (vendor land pattern, origin = body centre, 3D model attached)
  3d/Vicor_PI352x_LGA_10x14.step            10 x 14 x 2.56 mm body
  3d/PA5120.481NLT.stp                      vendor model (copied from LIB_PA5120.481NLT.zip, not generated)

Sources: Vicor PI352x-00 datasheet rev 2.2 (pinout p.6, land pattern p.38),
         Pulse P894.A (PA5120 mechanical + suggested land pattern).
"""
import os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import Sym as S, dump
import stepbox

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = 'power_reg'
COLS = 'ABCDEFGHJK'                      # no I
ROWS = (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 14)

# ------------------------------------------------------------------ PI352x pin map (datasheet p.5-6)
SIG = {'A1': 'EAO', 'B1': 'COMP', 'C1': 'TRK', 'D1': 'SGND', 'E1': 'TEST5', 'F1': 'EN', 'G1': 'PWRGD',
       'H1': 'TEST4', 'J1': 'TEST3', 'K1': 'TEST2', 'A2': 'EAIN', 'K2': 'TEST1', 'A3': 'VDIFF',
       'K3': 'SYNCO', 'A4': 'VSN', 'K4': 'SYNCI', 'A5': 'VSP', 'K5': 'VDR', 'A6': 'VOUT', 'B6': 'VOUT'}


def pin_name(pad):
    if pad in SIG:
        return SIG[pad]
    c, r = pad[0], int(pad[1:])
    if r in (8, 9, 10):
        return 'VIN'
    if r == 14:
        return 'VS1'
    if r == 12:
        return 'PGND'
    if pad in ('B2', 'B3', 'B4', 'C2', 'C3', 'D2', 'D3', 'E2', 'E3'):
        return 'SGND'
    return 'PGND'


PADS = [c + str(r) for r in ROWS for c in COLS]
assert len(PADS) == 110


def uid():
    return str(uuid.uuid4())


def font(size=1.0, th=0.15):
    return [S('effects'), [S('font'), [S('size'), size, size], [S('thickness'), th]]]


def fp_prop(name, val, x, y, layer, hide=False):
    p = [S('property'), name, val, [S('at'), x, y, 0], [S('layer'), layer]]
    if hide:
        p.append([S('hide'), S('yes')])
    p += [[S('uuid'), uid()], font()]
    return p


def line(x0, y0, x1, y1, layer, w):
    return [S('fp_line'), [S('start'), x0, y0], [S('end'), x1, y1],
            [S('stroke'), [S('width'), w], [S('type'), S('solid')]], [S('layer'), layer], [S('uuid'), uid()]]


def rect(x0, y0, x1, y1, layer, w):
    return [line(x0, y0, x1, y0, layer, w), line(x1, y0, x1, y1, layer, w),
            line(x1, y1, x0, y1, layer, w), line(x0, y1, x0, y0, layer, w)]


def footprint(name, descr, tags, pads, body, crt, model, extra=()):
    fp = [S('footprint'), name, [S('version'), S('20260206')], [S('generator'), 'pcbnew'],
          [S('generator_version'), '10.0'], [S('layer'), 'F.Cu'], [S('descr'), descr], [S('tags'), tags],
          fp_prop('Reference', 'REF**', 0, crt[1] - 1.2, 'F.SilkS'),
          fp_prop('Value', name, 0, crt[3] + 1.2, 'F.Fab'),
          fp_prop('Datasheet', '', 0, 0, 'F.Fab', hide=True),
          fp_prop('Description', descr, 0, 0, 'F.Fab', hide=True),
          [S('attr'), S('smd')]]
    fp += rect(*body, 'F.Fab', 0.1)
    fp += rect(*crt, 'F.CrtYd', 0.05)
    fp += list(extra)
    fp += [[S('fp_text'), S('user'), '${REFERENCE}', [S('at'), 0, 0, 0], [S('layer'), 'F.Fab'],
            [S('uuid'), uid()], font()]]
    fp += pads
    fp.append([S('embedded_fonts'), S('no')])
    fp.append([S('model'), '${KIPRJMOD}/3d/' + model,
               [S('offset'), [S('xyz'), 0, 0, 0]], [S('scale'), [S('xyz'), 1, 1, 1]],
               [S('rotate'), [S('xyz'), 0, 0, 0]]])
    return fp


def smd(num, x, y, w, h, paste=None, shape='rect'):
    p = [S('pad'), num, S('smd'), S(shape), [S('at'), x, y], [S('size'), w, h],
         [S('layers'), 'F.Cu', 'F.Paste', 'F.Mask']]
    if paste is not None:   # smaller stencil opening than copper
        p.append([S('solder_paste_margin'), round(-(w - paste) / 2, 4)])
    p.append([S('uuid'), uid()])
    return p


def vicor_fp():
    pads = []
    for pad in PADS:
        c, r = COLS.index(pad[0]), int(pad[1:])
        x, y = round(-4.5 + c, 3), round(-6.5 + (r - 1), 3)
        pads.append(smd(pad, x, y, 0.55, 0.55, paste=0.45))   # 0.55 copper, 0.45 stencil (datasheet p.38)
    silk = rect(-5.11, -7.11, 5.11, 7.11, 'F.SilkS', 0.12)
    silk = [s for s in silk]
    silk.append([S('fp_circle'), [S('center'), -5.6, -7.4], [S('end'), -5.45, -7.4],
                 [S('stroke'), [S('width'), 0.2], [S('type'), S('solid')]], [S('fill'), S('yes')],
                 [S('layer'), 'F.SilkS'], [S('uuid'), uid()]])
    return footprint('Vicor_LGA-110_10x14mm_PI352x',
                     'Vicor PI352x-00 / PI332x 10x14 mm LGA SiP, 110 pads 0.55 mm on 1.00 mm grid, 0.45 mm stencil '
                     '(PI352x-00 datasheet rev 2.2 p.38). Pin 1 (A1, EAO) top-left.',
                     'Vicor PI3526 PI3525 PI3523 ZVS buck LGA',
                     pads, (-5, -7, 5, 7), (-5.35, -7.35, 5.35, 7.35), 'Vicor_PI352x_LGA_10x14.step', silk)


def pulse_fp():
    # vendor land pattern (Pulse P894 / supplied PA5120_PUL), re-origined to body centre:
    # pads 1,2: 3.7 x 2.7 at x = +/-5.45 ; tab 3: 3.0 x 2.0 ; 9.0 mm gap between pad rows -> centres 11.35 apart
    pads = [smd('1', -5.45, -5.675, 3.7, 2.7), smd('2', 5.45, -5.675, 3.7, 2.7), smd('3', 0, 5.675, 3.0, 2.0)]
    silk = [line(-8.8, -3.8, -8.8, 7.15, 'F.SilkS', 0.12), line(8.8, -3.8, 8.8, 7.15, 'F.SilkS', 0.12),
            line(-8.8, 7.15, -1.85, 7.15, 'F.SilkS', 0.12), line(1.85, 7.15, 8.8, 7.15, 'F.SilkS', 0.12),
            line(-3.25, -7.15, 3.25, -7.15, 'F.SilkS', 0.12),
            [S('fp_circle'), [S('center'), -8.0, -7.6], [S('end'), -7.85, -7.6],
             [S('stroke'), [S('width'), 0.2], [S('type'), S('solid')]], [S('fill'), S('yes')],
             [S('layer'), 'F.SilkS'], [S('uuid'), uid()]]]
    return footprint('Pulse_PA5120',
                     'Pulse PA5120.xxxNLT power bead 17.3 x 14.0 x 6.5 mm; pads 1-2 winding, pad 3 mechanical tab '
                     '(no electrical connection). Land pattern per Pulse P894.A.',
                     'inductor PA5120 Vicor Picor',
                     pads, (-8.65, -7.0, 8.65, 7.0), (-9.15, -7.6, 9.15, 7.6), 'PA5120.481NLT.stp', silk)   # vendor model (LIB_PA5120.481NLT.zip)


def write_fp(fp):
    with open(os.path.join(HERE, LIB + '.pretty', fp[1] + '.kicad_mod'), 'w') as f:
        f.write(dump(fp) + '\n')


# ------------------------------------------------------------------ symbols
def sfont():
    return [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]


def sprop(name, val, x, y, hide=False, justify=None):
    p = [S('property'), name, val, [S('at'), x, y, 0]]
    if hide:
        p.append([S('hide'), S('yes')])
    e = sfont()
    if justify:
        e.append([S('justify'), S(justify)])
    p += [[S('show_name'), S('no')], [S('do_not_autoplace'), S('no')], e]
    return p


def spin(etype, x, y, ang, name, num, hide=False):
    p = [S('pin'), S(etype), S('line'), [S('at'), x, y, ang], [S('length'), 2.54]]
    if hide:
        p.append([S('hide'), S('yes')])
    p += [[S('name'), name, sfont()], [S('number'), num, sfont()]]
    return p


def ssym(name, ref, value, fp, ds, desc, box, pins, extra_graphics=()):
    x0, y0, x1, y1 = box
    return [S('symbol'), name,
            [S('pin_names'), [S('offset'), 1.016]],
            [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
            [S('in_pos_files'), S('yes')], [S('duplicate_pin_numbers_are_jumpers'), S('no')],
            sprop('Reference', ref, x0, y0 + 1.27, justify='left'),
            sprop('Value', value, x0, y1 - 1.27, justify='left'),
            sprop('Footprint', fp, 0, 0, hide=True),
            sprop('Datasheet', ds, 0, 0, hide=True),
            sprop('Description', desc, 0, 0, hide=True),
            [S('symbol'), name + '_0_1',
             [S('rectangle'), [S('start'), x0, y0], [S('end'), x1, y1],
              [S('stroke'), [S('width'), 0.254], [S('type'), S('default')]],
              [S('fill'), [S('type'), S('background')]]]] + list(extra_graphics),
            [S('symbol'), name + '_1_1'] + pins,
            [S('embedded_fonts'), S('no')]]


def pi3526_sym():
    """Grouped power pins are stacked: one visible pin per group, the rest hidden at the same point (passive)."""
    groups = {}
    for pad in PADS:
        groups.setdefault(pin_name(pad), []).append(pad)
    W = 15.24
    left = [('VIN', 'passive'), None, ('EN', 'input'), ('PWRGD', 'open_collector'), ('VDR', 'power_out'),
            None, ('SYNCI', 'input'), ('SYNCO', 'output'), None,
            ('TEST1', 'passive'), ('TEST2', 'passive'), ('TEST3', 'passive'), ('TEST4', 'passive'),
            ('TEST5', 'passive')]
    right = [('VS1', 'passive'), ('VOUT', 'passive'), None, ('EAIN', 'input'), ('EAO', 'output'),
             ('COMP', 'passive'), ('TRK', 'passive'), None, ('VSP', 'input'), ('VSN', 'input'),
             ('VDIFF', 'output')]
    pins = []

    def add(name, etype, x, y, ang):
        nums = groups[name]
        for i, n in enumerate(nums):
            pins.append(spin(etype, x, y, ang, name, n, hide=i > 0))

    top = 15.24
    for i, e in enumerate(left):
        if e:
            add(e[0], e[1], -W - 2.54, top - i * 2.54, 0)
    for i, e in enumerate(right):
        if e:
            add(e[0], e[1], W + 2.54, top - i * 2.54, 180)
    yb = top - len(left) * 2.54
    add('PGND', 'passive', -5.08, yb - 2.54, 90)
    add('SGND', 'passive', 5.08, yb - 2.54, 90)
    box = (-W, top + 2.54, W, yb)
    sym = ssym('PI3526-00-LGIZ', 'U', 'PI3526-00-LGIZ',
                LIB + ':Vicor_LGA-110_10x14mm_PI352x', 'power_reg/ds_PI352x-00.pdf',
                'Vicor PI3526-00 ZVS buck SiP, 30-60 Vin, 12 V (6.5-14 V) 18 A. Pair with Pulse PA5120.481NLT. '
                'Stacked pins: VIN x30, VS1 x10, PGND x51, SGND x10, VOUT x2.', box, pins)
    sym[9] = sprop('Value', 'PI3526-00-LGIZ', 7.62, yb - 3.81, justify='left')
    return sym


def pa5120_sym():
    arcs = []
    for i in range(4):
        x = -3.81 + i * 2.54 + 1.27
        arcs.append([S('arc'), [S('start'), x - 1.27, 0], [S('mid'), x, 1.27], [S('end'), x + 1.27, 0],
                     [S('stroke'), [S('width'), 0.254], [S('type'), S('default')]], [S('fill'), [S('type'), S('none')]]])
    pins = [spin('passive', -7.62, 0, 0, '1', '1'), spin('passive', 7.62, 0, 180, '2', '2'),
            spin('no_connect', 0, -5.08, 90, 'TAB', '3', hide=True)]
    sym = ssym('PA5120.481NLT', 'L', 'PA5120.481NLT 480nH', LIB + ':Pulse_PA5120', 'power_reg/DATASHEET_P894.pdf',
               'Pulse 0.48 uH 32 A power bead, 1.7 mOhm (Vicor PI3526 approved inductor). Pin 3 = mechanical tab.',
               (-5.08, 2.54, 5.08, -1.27), pins)
    # inductor drawn as arcs, not a box
    sym[13] = [S('symbol'), 'PA5120.481NLT_0_1'] + arcs
    sym[8] = sprop('Reference', 'L', 0, 3.81)
    sym[9] = sprop('Value', 'PA5120.481NLT 480nH', 0, -2.54)
    return sym


def pfet_sym():
    """onsemi FDMS86163P (-100 V, 22 mOhm, Power56): stock Device:Q_PMOS graphics, pins renumbered to the
    TDSON-8-1 / Power56 pads: S = 1,2,3 (stacked), G = 4, D = 5 (tab)."""
    import copy, symlib
    q = copy.deepcopy(symlib.from_stock('Device:Q_PMOS'))
    q[1] = 'FDMS86163P'
    num = {'D': ['5'], 'G': ['4'], 'S': ['1', '2', '3']}
    for sub in [x for x in q if isinstance(x, list) and x and x[0] == 'symbol']:
        sub[1] = sub[1].replace('Q_PMOS', 'FDMS86163P')
        new = []
        for item in sub[2:]:
            if isinstance(item, list) and item and item[0] == 'pin':
                nm = [x for x in item if isinstance(x, list) and x and x[0] == 'number'][0]
                for i, n in enumerate(num[nm[1]]):
                    pin = copy.deepcopy(item)
                    [x for x in pin if isinstance(x, list) and x and x[0] == 'number'][0][1] = n
                    if i:
                        pin.insert(5, [S('hide'), S('yes')])
                    new.append(pin)
            else:
                new.append(item)
        sub[2:] = new
    for x in q:
        if isinstance(x, list) and x and x[0] == 'property':
            if x[1] == 'Value':
                x[2] = 'FDMS86163P'
            elif x[1] == 'Footprint':
                x[2] = 'Package_TO_SOT_SMD:TDSON-8-1'
            elif x[1] == 'Description':
                x[2] = 'P-MOSFET -100 V -50 A 22 mOhm, onsemi Power56 (5x6). Inrush / anti-spark soft-start switch.'
            elif x[1] == 'Reference':
                x[2] = 'Q'
    return q


def write_syms():
    lib = [S('kicad_symbol_lib'), [S('version'), S('20251024')], [S('generator'), 'kicad_symbol_editor'],
           [S('generator_version'), '10.0'], pi3526_sym(), pa5120_sym(), pfet_sym()]
    with open(os.path.join(HERE, LIB + '.kicad_sym'), 'w') as f:
        f.write(dump(lib) + '\n')


# ------------------------------------------------------------------ STEP models
def write_steps():
    DARK, MARK, CU, TIN = (0.15, 0.15, 0.17), (0.85, 0.85, 0.85), (0.80, 0.55, 0.25), (0.82, 0.82, 0.84)
    stepbox.write(os.path.join(HERE, '3d', 'Vicor_PI352x_LGA_10x14.step'), 'Vicor_PI352x_LGA_10x14',
                  [((-5, -7, 0.05, 5, 7, 2.56), DARK), ((-4.6, -6.6, 2.56, -3.9, -5.9, 2.58), MARK)])
    # PA5120: vendor STEP from LIB_PA5120.481NLT.zip is used (3d/PA5120.481NLT.stp); body-centred, matches pads.


if __name__ == '__main__':
    write_fp(vicor_fp())
    write_fp(pulse_fp())
    write_syms()
    write_steps()
    print('wrote power_reg.kicad_sym, power_reg.pretty/*, 3d/*.step')
