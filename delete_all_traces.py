#!/usr/bin/env python3
"""Delete every trace and via from the CouchBot PCB so routing can start over.

Keeps: footprints, board outline, zones (pours), text, graphics, net assignments.
Removes: all tracks (straight + arc) and all vias, on every layer.
Also clears the zones' old fill so it doesn't show stale copper; press B in KiCad to refill.

A timestamped backup of the board is written next to it before anything changes.

Usage (close the PCB editor in KiCad first):
    python3 delete_all_traces.py                  # uses CouchBot.kicad_pcb next to this script
    python3 delete_all_traces.py path/to/board.kicad_pcb
    python3 delete_all_traces.py --dry-run        # only report what would be removed

Needs only Python 3.8+ (no KiCad Python, no packages).
"""
import argparse
import datetime
import os
import re
import shutil
import sys

DEFAULT_BOARD = "CouchBot.kicad_pcb"

# Top-level board items are written by KiCad as "\n\t(<kind>\n ... \n\t)".
ROUTING_ITEM = re.compile(r"\n\t\((segment|arc|via)\n.*?\n\t\)(?=\n)", re.S)
# Zone fill data lives inside each zone as "\n\t\t(filled_polygon\n ... \n\t\t)".
ZONE_FILL = re.compile(r"\n\t\t\(filled_polygon\n.*?\n\t\t\)(?=\n)", re.S)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default=os.path.join(here, DEFAULT_BOARD),
                    help=f"board file (default: {DEFAULT_BOARD} next to this script)")
    ap.add_argument("--dry-run", action="store_true", help="report counts, change nothing")
    args = ap.parse_args()

    board = os.path.abspath(args.board)
    if not os.path.isfile(board) or not board.endswith(".kicad_pcb"):
        sys.exit(f"Not a .kicad_pcb file: {board}")

    with open(board, encoding="utf-8", newline="") as f:
        text = f.read()
    if not text.lstrip().startswith("(kicad_pcb"):
        sys.exit(f"{board} doesn't look like a KiCad board file.")
    if "\r\n" in text:  # normalise Windows line endings so the patterns match, restore on write
        text, crlf = text.replace("\r\n", "\n"), True
    else:
        crlf = False

    counts = {"segment": 0, "arc": 0, "via": 0}

    def drop(m):
        counts[m.group(1)] += 1
        return ""

    new = ROUTING_ITEM.sub(drop, text)
    new, fills = ZONE_FILL.subn("", new)

    print(f"Board: {board}")
    print(f"  traces: {counts['segment']} straight + {counts['arc']} arc")
    print(f"  vias:   {counts['via']}")
    print(f"  zone fill blocks cleared: {fills}")

    if sum(counts.values()) == 0:
        print("Nothing to delete - the board already has no traces or vias.")
        return
    if args.dry_run:
        print("Dry run: no changes made.")
        return

    lock = os.path.join(os.path.dirname(board), "~" + os.path.basename(board) + ".lck")
    if os.path.exists(lock):
        print(f"WARNING: {os.path.basename(lock)} exists - the board may be open in KiCad.\n"
              "         If it is, close it WITHOUT saving after this, or KiCad will put the traces back.")

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = f"{board}.{stamp}.bak"
    shutil.copy2(board, backup)

    if crlf:
        new = new.replace("\n", "\r\n")
    with open(board, "w", encoding="utf-8", newline="") as f:
        f.write(new)

    print(f"Done. Backup saved as {os.path.basename(backup)}")
    print("Next: open the board in KiCad and press B to refill the ground pour.")


if __name__ == "__main__":
    main()