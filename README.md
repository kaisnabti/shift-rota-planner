# Shift rota planner

Builds a weekly staff rota from two spreadsheets: who can work when, and which shifts need covering.

It fills every shift it can without breaking the rules, shares the hours fairly, keeps the wage bill down, and tells you in plain words why any shift is still empty.

![Example rota](docs/rota.png)

## Why I built it

I have worked shifts at events, a food counter and a members' club. In every one, a manager lost hours each week building the rota by hand, and people still ended up on a late finish followed by an early start. This does the first draft in under a second.

## Rules it never breaks

- The person has the right role and is available for the whole shift.
- Nobody is on two shifts at once.
- Nobody goes over their weekly hours.
- Nobody works more than 12 hours in a day.
- At least 11 hours of rest between two working days, as UK working time rules require for adult workers.

After that it aims for three things, in this order: fill the shifts, share hours in proportion to what each person asked for, and use the cheaper person when everything else is equal.

## Run it

No installs needed, only Python 3.10 or newer.

```bash
python -m rota examples/staff.csv examples/shifts.csv --html rota.html --csv rota.csv
```

It prints the rota, each person's hours and pay, and the total wage bill. The `--html` page is made for printing and pinning on the wall.

When a shift cannot be filled, it says why:

```
2 shift(s) could not be filled:
  Sat 17:00-23:59 bar: Amira would go over 30 hours; Chloe would work more than 12 hours that day; Isla would go over 20 hours
```

That tells the manager what to do: ask Amira for extra hours, or hire for Saturday nights.

## The input files

`staff.csv`

```
name,roles,max_hours,hourly_rate,available
Amira,bar;floor,30,13.50,mon 16:00-23:59;fri 16:00-23:59;sat 10:00-23:59
```

`shifts.csv`

```
day,start,end,role,people
fri,17:00,23:59,bar,2
```

## How it works

1. **Hardest shifts first.** Shifts that few people can cover are filled before the easy ones.
2. **Local search.** It then tries thousands of small changes, moving a shift to someone else or swapping two people, and keeps a change only when the rota gets better.
3. **Several attempts.** The search is random, so it runs five times and keeps the best result.

The code is in `rota/solver.py` and is about 150 lines.

## Tests

```bash
pip install pytest
python -m pytest
```

One test tries every possible rota for a small week by brute force and checks that the solver finds the same best answer. Another checks every rule on the example week with separate code.

## Limits

- One week at a time, and shifts cannot run past midnight.
- No holiday requests or "don't put me with X" preferences yet.
- On big weeks the answer is good but not guaranteed to be the best possible.
- It is a planning aid, not legal advice. Check breaks and rules for under-18s yourself.

## Licence

MIT
