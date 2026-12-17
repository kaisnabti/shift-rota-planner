"""Turns a finished rota into text, CSV and a printable HTML page."""
import csv
import html
from collections import defaultdict

from .model import DAYS, fmt
from .solver import why_unfilled


def summary(rota, staff, shifts):
    rows = []
    for p in staff:
        mine = rota.shifts_of(p.name, shifts)
        hours = sum(s.hours for s in mine)
        rows.append({"name": p.name, "shifts": len(mine), "hours": hours,
                     "max_hours": p.max_hours, "pay": hours * p.rate})
    return rows


def to_text(rota, staff, shifts):
    lines = []
    for day in range(7):
        todays = sorted((s for s in shifts if s.day == day), key=lambda s: (s.start, s.role))
        if not todays:
            continue
        lines.append(DAYS[day].upper())
        for s in todays:
            who = rota.assigned.get(s.id, "** NOBODY **")
            lines.append(f"  {fmt(s.start)}-{fmt(s.end)}  {s.role:<11} {who}")
    lines.append("")
    lines.append(f"{'Name':<10}{'Shifts':>7}{'Hours':>8}{'Max':>6}{'Pay':>10}")
    rows = summary(rota, staff, shifts)
    for r in rows:
        lines.append(f"{r['name']:<10}{r['shifts']:>7}{r['hours']:>8.1f}{r['max_hours']:>6g}{r['pay']:>10.2f}")
    lines.append(f"Wage bill for the week: £{sum(r['pay'] for r in rows):.2f}")
    if rota.unfilled:
        lines.append("")
        lines.append(f"{len(rota.unfilled)} shift(s) could not be filled:")
        for s in rota.unfilled:
            lines.append(f"  {s.label()}: {why_unfilled(s, staff, rota, shifts)}")
    else:
        lines.append("Every shift is filled.")
    return "\n".join(lines)


def to_csv(rota, shifts, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["day", "start", "end", "role", "name"])
        for s in sorted(shifts, key=lambda s: (s.day, s.start, s.role)):
            w.writerow([DAYS[s.day], fmt(s.start), fmt(s.end), s.role, rota.assigned.get(s.id, "")])


def to_html(rota, staff, shifts, path, title="Rota"):
    e = html.escape
    grid = defaultdict(list)                       # (name, day) -> shifts
    for s in shifts:
        name = rota.assigned.get(s.id)
        if name:
            grid[(name, s.day)].append(s)
    days = [d for d in range(7) if any(s.day == d for s in shifts)]
    out = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)}</title>
<style>
body{{font:15px/1.45 system-ui,sans-serif;color:#1b2430;margin:24px;}}
h1{{margin:0 0 4px}} table{{border-collapse:collapse;width:100%;margin:16px 0}}
th,td{{border:1px solid #d9dee5;padding:8px;text-align:left;vertical-align:top}}
th{{background:#f1f4f8}} .s{{background:#e3edfb;border-radius:6px;padding:3px 6px;margin:2px 0;display:block;white-space:nowrap}}
.gap{{background:#fde2e1;border:1px solid #e6a5a1;border-radius:8px;padding:10px 14px}}
.num{{text-align:right}} @media print{{body{{margin:8mm}}}}
</style></head><body><h1>{e(title)}</h1>"""]
    out.append("<div style='overflow-x:auto'><table><tr><th>Name</th>" + "".join(f"<th>{DAYS[d].title()}</th>" for d in days)
               + "<th class='num'>Hours</th><th class='num'>Pay</th></tr>")
    total = 0
    for r in summary(rota, staff, shifts):
        total += r["pay"]
        cells = ""
        for d in days:
            items = sorted(grid[(r["name"], d)], key=lambda s: s.start)
            cells += "<td>" + "".join(f"<span class='s'>{fmt(s.start)}-{fmt(s.end)} {e(s.role)}</span>" for s in items) + "</td>"
        out.append(f"<tr><td><b>{e(r['name'])}</b></td>{cells}<td class='num'>{r['hours']:.1f} / {r['max_hours']:g}</td>"
                   f"<td class='num'>£{r['pay']:.2f}</td></tr>")
    out.append(f"<tr><th colspan='{len(days) + 2}'>Wage bill for the week</th><th class='num'>£{total:.2f}</th></tr></table></div>")
    if rota.unfilled:
        out.append(f"<div class='gap'><b>{len(rota.unfilled)} shift(s) not filled</b><ul>")
        for s in rota.unfilled:
            out.append(f"<li>{e(s.label())}: {e(why_unfilled(s, staff, rota, shifts))}</li>")
        out.append("</ul></div>")
    else:
        out.append("<p>Every shift is filled.</p>")
    out.append("</body></html>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
