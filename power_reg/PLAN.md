# CouchBot power board: 50 V → 12 V, 6× XT30 out, DroneCAN

Nov 16, 2026 · **KiCad 10** · **fab: OSH Park 2-layer, 2 oz, 0.8 mm** · project: `power_reg/kicad/`

**Update (Dec 3, BOM / sourcing):** every part now has hidden `Manufacturer`, `MPN` and `DigiKey_PN` fields (schematic and PCB), checked live against the Digi-Key API (`../check_stock.py power_reg/power_reg_DigiKey_BOM.csv`). Order files: `power_reg_DigiKey_BOM.csv` / `power_reg_DigiKey_QuickAdd.txt` (2 boards). Swaps for stock: **Q1 FDMS86163P → MCC MCAC25P10Y-TP** (FDMS86163P had a 78-week lead time; same 5×6 S-S-S-G / D pinout, -100 V, 56 mΩ max vs 22 mΩ; 10 ms SOA ~2 A at 45 V vs ~1 A, EAS 162 mJ, so the ~38 mJ soft-start pulse fits; conduction loss is negligible at the real 12 V load but would be ~1.8 W at the full 18 A), 1210 caps → TDK C3225X7S2A475K200AE / KEMET C1210C225K1RACTU / TDK C3225X7R1E226M250AB, C5 → GCM188R71H104KA57D, R5 → Vishay TNPW060311K1BEEA, D1 → Littelfuse SMCJ51A-E, XT30s → KaiFeng DFT-XT30UPB (Digi-Key carries no Amass). `generator/design.py` still lists the old MPNs, so don't regenerate the schematic.

**Update (Nov 16, XT30 genders):** J1 input is now **male XT30UPB-M**, and outputs J2–J6 are **female XT30UPB-F**. The footprint copper is identical, so only the part and 3D model changed.

**Update (Nov 16, soft-start fix):** added **C39, 220 nF 25 V X7R 0603 from Q1's gate node to its source**. An ngspice plug-in simulation (KiCad's bundled libngspice, generic P-FET model, swept Cgs 1.5–6 nF and plug-in edges of 50 ns–20 µs) showed that without it the 4.7 nF Miller cap couples the gate on at plug-in: 100–350 A peak and 3.6–11.7 V/µs at the PI3526 input (limit 1 V/µs). With C39 the peak is ≤1 A and the rate ≤0.06 V/µs, and VBAT reaches 45 V in ~4.7 ms. Each plug-in puts ~38 mJ into Q1, so check that against its SOA. The VBAT_RAW test pad was removed; test pads are now TP1 VBAT, TP2 SGND, TP3 PGOOD, TP4 EN, TP5 +12V.

**Update (Nov 16, later still):** removed JP1 REG_OFF (short TP EN to TP SGND for bring-up instead), the NUP2105L CAN ESD, and the 120 Ω + CAN_TERM jumper (this board only passes CAN through). COUT rows flipped so the +12V output current has a wide path from L1 to the outputs (the old layout squeezed all 18 A through a neck beside H1). One merged +12V pour, 1.6 mm thermal spokes, and GND via stitching (`generator/stitch.py`).

**Update (Nov 16, late): board shrunk to 75 × 50 mm** (from 86 × 56), still with 4× M4 corner holes. **5 XT30 outputs** (J2–J6, was 6), upright in a row on the bottom edge. Connectors renumbered: J7 CAN GH, J8 CAN 2.54 mm, J9 DroneCAN, J10 fan. Output caps are C34–C38. DRC: 0 violations.

**Update (Nov 16, evening): no motors on the 12 V bus.** Removed the B540C output Schottky, the 12× 10 µF per-port caps (each XT30 keeps one 100 nF), and both PTCs (DroneCAN pin 1 and the fan header are unfused). Refs shifted: green 12 V LED is now D5, per-port caps are C34–C39. The PCB has 3 mm rounded corners, a purple mask, and functional silk labels placed by `silk_place.py` (copied from mobot, 0.8 mm text only, connector labels kept off the connector bodies). The tables in §2 below still describe the older design.

Status: **schematic drawn** (`kicad/power_reg.kicad_sch`, PDF `power_reg_schematic.pdf`). ERC: 0 errors, 0 warnings. 96 parts.

**Update (Nov 16, later):** the input is now an **on-board anti-spark soft start** (the XT90-S job, done on the PCB): high-side P-FET Q1 FDMS86163P (-100 V, 22 mΩ, Power56); 330k gate pull-down against a 4.7 nF gate-drain cap ramps VBAT at ~20 V/ms (~2.5 ms), with 100k + 12 V zener on gate-source and a 100 Ω series gate resistor. Before the FET there's only SMCJ51A + 100 nF, so plugging in barely sparks. The MLCC damping leg and the 2× 2.2 µF connector caps were removed. Added **J11, a 12 V fan header** (2.54 mm 1×2, pin 1 +12V via 1.1 A PTC F2, pin 2 GND).

**Decisions (Nov 16):** no hot-swap stage (passive input: SMCJ51A + MLCC RC damping leg) · source = **12S LiPo** · **1 DroneCAN port** ·
**vertical XT30UPB**, with **M on the input, F on the outputs** (changed Nov 16 from mobot's F-in/M-out: the live side carries the female, so the 12 V outputs are shrouded sockets and J1 mates the battery's female lead) · board = 1 J1 in, J2-J7 out.
§2.1-2.2 (LM5069) below are **superseded** by the passive choice.

---

## 0. The regulator part number

The datasheet in this folder (`ds_PI352x-00.pdf`) and the inductor (`PA5120.481NLT`) describe the **PI3526-00-LGIZ**: 30–60 V in, 12 V out (trim 6.5–14 V), 18 A. Table 4 of the PI352x datasheet lists the PA5120.481NLT as an approved inductor for the PI3526.

The library zip (`LIB_PI3305-00-LGIZ.zip`) is for a **different part, the PI3305-00**. It is in the PI33xx family, which has an 8–36 V input, an I²C/ADJ/REM pinout and 123 pads. **50 V would destroy it**, and its footprint and pinout don't match the PI3526. I didn't use the zip. I built the PI3526 footprint and symbol from the datasheet instead (110 pads on a 1 mm grid, 0.55 mm copper, 0.45 mm stencil, pinout from p.6).

→ **Order PI3526-00-LGIZ**, not PI3305-00-LGIZ. You've since added `LIB_PI3526-00-LGIZ.zip`: its footprint matches mine pad for pad (all 110 pads, same names and positions). `LIB_PA5120.481NLT.zip` supplied the inductor STEP, which is now used.

---

## 1. Block diagram

```
XT30 IN (male)                                                       ┌─ XT30 OUT 1..6 (female) ── 2×10µF each
 50V ── TVS ── [hot-swap: LM5069 + 100V NFET] ── VIN ── CIN bank ──┐  │
 GND ──────────────────────────────────────────────────────────┐  │  │
                                                               │  PI3526 ── L1 PA5120 ── +12V ──┼─ DroneCAN 4P ×N (pin1 via PTC)
                                                               │  (SiP)                 COUT    └─ LED, TVS, Schottky, test pads
                                                               └──── GND (PGND, = battery −, = mounting holes)

CAN in: JST-GH 2P ─┬─ CANH/CANL ──┬── DroneCAN pins 2/3 (all ports in parallel)
        Dupont 1×2 ┘              ├── 120 Ω via solder jumper (CAN_TERM)
                                  └── NUP2105L ESD (SOT-23)
```

The converter is a non-isolated buck, so **GND is one net**: XT30 input −, all XT30 output −, DroneCAN pin 4, and the four M4 holes.

---

## 2. Schematic blocks (what will be drawn)

### 2.1 Input + protection
| Ref | Part | Connection | Why |
|---|---|---|---|
| J1 | XT30 **male** (battery side carries the female) | VIN_RAW / GND | Input |
| D1 | SMBJ58A (SMB) | VIN_RAW → GND | Hot-plug spike clamp. Standoff 58 V sits above a 13S max of 54.6 V; clamp 93.6 V stays under the 100 V rating of the LM5069 and the FET |
| C1–C2 | 2× 2.2 µF 100 V X7R 1210 | VIN_RAW → GND | Local HF at the connector |
| U2 | **LM5069** (VSSOP-10) hot-swap controller | — | See §2.2 |
| Q1 | 100 V N-FET, SuperSO8/SON5×6 (e.g. BSC040N10NS5 or CSD19534Q5A) | VIN_RAW → VIN | Pass FET |
| R_S | ~6 mΩ 2512 sense | — | ~9 A current limit, 2× circuit breaker |

### 2.2 Why a hot-swap stage
The PI3526 has a **maximum input slew of 1 V/µs** (datasheet, input specs). Plugging an XT30 straight into an all-MLCC input ramps at tens of V/µs. It also rings up toward 2× the battery voltage (~100 V), which is over the SiP's **75 V absolute maximum**. The LM5069 ramps VIN slowly (gate-cap dv/dt, ~10 ms to 50 V). It adds UVLO (~32 V) and OV shutoff (~58 V, which also protects against regen spikes on a shared motor bus), plus a circuit breaker. This is the one block you didn't ask for, so §5 asks whether to keep it.

### 2.3 Regulator core (PI3526, U1)
| Pin(s) | Connection |
|---|---|
| VIN (×30) | VIN, decoupled by **CIN** below |
| VS1 (×10) | L1 pin 1 (PA5120.481NLT). L1 pin 2 = +12V |
| VOUT (A6, B6) | +12V (after L1), Kelvin trace from the COUT bank |
| PGND (×51) | GND |
| SGND (×10) | **SGND**, a local net and copper island. SGND and PGND are star-connected **inside** the SiP, so they get no external tie |
| EAIN | divider tap: **R1 = 11.1 k 0.1 %** (+12V→EAIN), **R2 = 1.00 k 0.1 %** (EAIN→SGND). V = 0.99 V × 12.1 = **11.98 V** |
| COMP | **C_COMP 4.7 nF C0G** → SGND (datasheet default) |
| TRK | **C_TRK 220 nF X7R** → SGND. Soft start ≈ (220 n + 47 n int) × 1 V / 50 µA ≈ **5 ms**, gentler on six loads' input caps |
| EN | Floating = on. Test pad + **solder jumper to SGND** (bridge = off). Optional: bring out to a 2-pin header for a remote kill |
| PWRGD | 10 k pull-up to VDR_F, plus a test pad |
| VDR | **1 k series → VDR_F, 100 nF → SGND** (datasheet: every VDR load ≥ 1 kΩ series + 0.1 µF; ≤ 2 mA total) |
| SYNCI | SGND (required when unused) |
| SYNCO | NC |
| VSP | SGND. **VSN tied to VDIFF** (unused diff amp in unity gain, per datasheet) |
| EAO | NC |
| TEST1–5 | SGND |
| L1 pin 3 (tab) | Mechanical only, on its own copper island (thermal), no net |

### 2.4 Input capacitors (VIN side, all MLCC)
| Qty | Part | Placement |
|---|---|---|
| **10×** | 2.2 µF 100 V X7R 1210 (Murata GRM32ER72A225KA35L, datasheet Table 5) | Hugging the VIN row of the SiP, shortest loop to PGND |
| **6×** | 4.7 µF 100 V X7S 1210 (TDK C3225X7S2A475K200AB) | Bulk, between the FET and the SiP |
| 2× | 100 nF 100 V X7R 0603 | At the SiP VIN corners (HF) |
| (DNP) | 0.22 Ω 2512 + 2× 4.7 µF 100 V | Optional MLCC RC damping leg, only if the input rings on the bench |

About 30 µF effective at 50 V after DC-bias derating (the datasheet's baseline is 10× 2.2 µF).

### 2.5 Output capacitors (+12V, all MLCC)
| Qty | Part | Placement |
|---|---|---|
| **10×** | 22 µF 25 V X7R 1210 (Murata GRM32ER71E226KE15L) | Between L1 pin 2 and the SiP VOUT/PGND, closing the AC loop of datasheet Fig. 100 |
| **12×** | 10 µF 25 V X7R 1210 (Murata GRM32DR71E106MA12L, Table 5), **2 per XT30 output** | At each output connector |
| 6× | 100 nF 50 V 0603 | One per XT30 output (HF) |

About 120 µF effective at the regulator, versus the datasheet baseline of 8× 10 µF (about 45 µF effective). Vicor asks for at least 120 µF only when trimmed below 10 V, so more ceramic is allowed. I'd still check the loop in Vicor PowerBench before ordering.

### 2.6 Output protection + indication
| Ref | Part | Connection |
|---|---|---|
| D2 | SMBJ15A | +12V → GND (OVP_ABS is 14.6–15.7 V, so it never conducts at 12 V) |
| D3 | B540C (40 V 5 A Schottky, SMC) | Cathode +12V, anode GND. **Datasheet recommends this** for inductive loads and long cables (motors) |
| D4 + R | Green 0603 LED + 10 k | +12V present (~1 mA) |
| D5 + R | Red 0603 LED + 47 k **0805** (150 V rated) | VIN present (~1 mA, 50 mW) |
| TP | Test pads | VBAT, SGND, PWRGD, EN, +12V (VBAT_RAW test pad removed Nov 16) |

### 2.7 Outputs
- **J2–J7: 6× XT30 female**, pin 1 = +12V, pin 2 = GND. They share the 18 A regulator limit (each XT30 is rated about 15–20 A continuous). There are no per-output fuses. The PI3526 current limit (20.7 A, hiccup) protects the board, not the wiring. Per-port fuses or eFuses can be added if you want them.

### 2.8 CAN pass-through → DroneCAN with 12 V
| Ref | Part | Pins |
|---|---|---|
| J8 | JST-GH 2P (SM02B-GHS-TB) | 1 CANH, 2 CANL |
| J9 | 2.54 mm 1×02 header (Dupont) | 1 CANH, 2 CANL |
| J10… | **DroneCAN JST-GH 4P (SM04B-GHS-TB)**, same as the CouchBot module board | 1 **+12V** (through PTC), 2 CANH, 3 CANL, 4 GND |
| F1… | Littelfuse 1812L110/16DR PTC, 1.1 A hold, 16 V, one per DroneCAN port | GH contacts are rated ~1 A, so a short on one cable can't cook it |
| R_T + JP1 | 120 Ω 0805 + SolderJumper_2_Open "CAN_TERM" | CANH–CANL, open by default |
| U3 | NUP2105L (SOT-23, 24 V working) | CANH/CANL ESD, survives a 12 V short |

**Note:** the 2-pin CAN inputs carry no ground. The CAN source must share ground with this board through the battery − / XT30 return, or CAN won't work reliably. A 3-pin input (CANH/CANL/GND) would be safer. Tell me if you'd like that.

### 2.9 Mechanical
- **4× M4 mounting holes** (`MountingHole_4.3mm_M4_Pad_Via`), all on **GND**.
- Proposed board **≈ 85 × 65 mm**: input XT30 on one short edge, 6 output XT30s along the opposite long edge, GH/Dupont/DroneCAN on the remaining edge.

---

## 3. Layout notes (2-layer, 2 oz, 0.8 mm)
- **Thermal is the real limit.** The 18 A rating holds only while the PCB at the SiP's VIN/VS1 pins stays **≤ 80 °C**, then derates linearly to 0 A at 120 °C (Fig. 82, measured on a 4-layer 3×3" board). At ~95 % efficiency, 18 A out loses about 10 W in the SiP and inductor. On a 2-layer 0.8 mm board, plan on **~10–12 A continuous without airflow**. Getting more takes large pours on both sides, many thermal vias, and a fan or heat sink.
- **LGA escape on 2 layers:** the 1 mm grid with 0.55 mm pads leaves 0.45 mm gaps. That's too tight for a via between pads, and only marginal for a trace at 2 oz rules. The signal pins are all on the perimeter (row 1, column A, column K), so they escape outward. The central PGND block (rows 2–6) has to reach bottom-layer GND through **vias in the PGND pads** (OSH Park doesn't fill them, so they're small, ~0.3 mm, and may wick some solder) or through the row 7 channel and K6. Row 12 PGND exits both sides.
- Hot loop: CIN → VIN row → SiP → PGND row 12 → CIN must be as short as possible (datasheet Fig. 100). The inductor sits directly beyond the VS1 row (row 14), and COUT closes back to PGND.
- **SGND** island under rows 1–3 (left), with R1/R2/C_COMP/C_TRK right at the pins. Run the R1 sense trace from the COUT bank.
- Design rules: I'll check OSH Park's 2 oz service rules before layout. Until then I'll assume **8 mil trace/space** (the 1 oz service is 6/6), 10 mil drill, 5 mil annular ring.

---

## 4. BOM summary (MLCC everywhere)
| Item | Qty |
|---|---|
| PI3526-00-LGIZ | 1 |
| PA5120.481NLT | 1 |
| 2.2 µF 100 V 1210 | 12 |
| 4.7 µF 100 V 1210 | 6 (+2 DNP) |
| 22 µF 25 V 1210 | 10 |
| 10 µF 25 V 1210 | 12 |
| 100 nF 0603 (100 V / 50 V) | 8 + misc |
| XT30 male / female | 1 / 6 |
| JST-GH 2P / 4P, 1×02 header | 1 / N / 1 |
| LM5069 + 100 V FET + sense R | 1 each (if kept) |
| SMBJ58A, SMBJ15A, B540C, NUP2105L | 1 each |
| 1812L110/16DR PTC | N |

---

## 5. Open questions (answer these, then I'll draw the schematic)
1. **Hot-swap stage (LM5069):** keep it (recommended, for the 1 V/µs and 75 V limits), or go passive (TVS + caps only, plug in with a switch or precharge)?
2. **Source:** 12S LiPo (50.4 V max), 13S Li-ion (54.6 V), or a 48 V supply? This sets the UVLO/OV resistors.
3. **How many DroneCAN 4P outputs:** 1, 2, or 6 (one per XT30)?
4. **XT30 style:** vertical XT30UPB (the footprints from the mobot board) or right-angle XT30PW?
5. Board outline, mount-hole pattern, or max-size constraints?

---

## 6. Already built (library, `power_reg/kicad/`)
- `power_reg.kicad_sym`: **PI3526-00-LGIZ** (stacked power pins) and **PA5120.481NLT**
- `power_reg.pretty/Vicor_LGA-110_10x14mm_PI352x`: from datasheet p.38, pin A1 top-left
- `power_reg.pretty/Pulse_PA5120`: Pulse land pattern, origin moved to the body centre
- `3d/PA5120.481NLT.stp`: **vendor inductor 3D model** (from `LIB_PA5120.481NLT.zip`). Its origin is the body centre and its terminals line up with the pads
- `3d/Vicor_PI352x_LGA_10x14.step`: 10 × 14 × 2.56 mm body
- `generator/libs.py` regenerates all of the above (`python3 -I generator/libs.py`)
- XT30 footprints and STEPs will be copied from `~/Desktop/mobot/mainboard/kicad`. The schematic will use the mobot generator style: one sheet, titled blue blocks, power symbols, global labels only between blocks.


---

## 7. Layout v1 (Nov 16)
`kicad/power_reg.kicad_pcb`, **86 × 56 mm**, generated by `kicad/generator/build_pcb.py`. DRC: 0 errors and 0 unconnected pads. 27 silkscreen/field warnings remain (refdes overlaps, the XT30 +/− marks touching the neighbouring outline). Placement copies Fig. 100 (mirrored), with the XT30 outputs grouped on the left edge and the M4 holes in the corners.
Schematic changes made for layout: the duplicate VBAT test pad (block B "VIN") was removed, and the JST-GH mounting pins are tied to GND.
Still to check by hand: OSH Park's 2 oz service rules (I used 0.2 mm clearance, 0.25 mm tracks, 0.25/0.5 mm vias); vias in the LGA PGND pads (unfilled, so expect some solder wicking); silk cleanup; the Q1 SOA during the ~2.5 ms ramp.
