"""Usage:  python -m rota examples/staff.csv examples/shifts.csv [--html rota.html] [--csv rota.csv]"""
import argparse

from . import load_staff, load_shifts, solve
from .report import to_text, to_csv, to_html

parser = argparse.ArgumentParser(description="Build a weekly staff rota")
parser.add_argument("staff")
parser.add_argument("shifts")
parser.add_argument("--html", help="write a printable page")
parser.add_argument("--csv", help="write the rota as a spreadsheet file")
parser.add_argument("--seed", type=int, default=1)
args = parser.parse_args()

staff = load_staff(args.staff)
shifts = load_shifts(args.shifts)
rota = solve(staff, shifts, seed=args.seed)
print(to_text(rota, staff, shifts))
if args.html:
    to_html(rota, staff, shifts, args.html, title="Weekly rota")
if args.csv:
    to_csv(rota, shifts, args.csv)
