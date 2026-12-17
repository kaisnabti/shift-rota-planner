"""Builds a weekly rota.

Hard rules (never broken):
  - the person has the role and is available for the whole shift
  - nobody works two shifts at the same time
  - nobody goes over their weekly hours
  - at least 11 hours of rest between two working days (UK Working Time
    Regulations). Back-to-back shifts on the same day count as one working day.
  - nobody works more than 12 hours in one day

After that the solver tries to: fill every shift, share hours fairly in
proportion to what each person asked for, and keep the wage bill down.

Method: fill the hardest shifts first (fewest possible people), then improve
the result with a simple local search that swaps and moves people around.
The search runs several times from different random seeds and keeps the best.
"""
import random
from dataclasses import dataclass, field

REST_MIN = 11 * 60
JOIN_GAP = 60          # shifts up to an hour apart count as one working day
MAX_DAY_HOURS = 12


@dataclass
class Rota:
    assigned: dict = field(default_factory=dict)     # shift id -> staff name
    unfilled: list = field(default_factory=list)     # list of Shift

    def shifts_of(self, name, shifts):
        return [s for s in shifts if self.assigned.get(s.id) == name]


def clashes(a, b):
    """True if one person cannot work both shifts."""
    if a.abs_start < b.abs_end and b.abs_start < a.abs_end:
        return True                                   # overlap
    first, second = (a, b) if a.abs_start <= b.abs_start else (b, a)
    gap = second.abs_start - first.abs_end
    if first.day == second.day and gap <= JOIN_GAP:
        return False                                  # a double shift
    return gap < REST_MIN


def allowed(person, shift, their_shifts):
    if not person.can_work(shift):
        return False
    if sum(s.hours for s in their_shifts) + shift.hours > person.max_hours:
        return False
    same_day = sum(s.hours for s in their_shifts if s.day == shift.day)
    if same_day + shift.hours > MAX_DAY_HOURS:
        return False
    return not any(clashes(shift, s) for s in their_shifts)


def cost(rota, staff, shifts):
    """Lower is better. Unfilled shifts are by far the worst thing."""
    by_name = {p.name: p for p in staff}
    hours = {p.name: 0.0 for p in staff}
    wages = 0.0
    for s in shifts:
        name = rota.assigned.get(s.id)
        if name:
            hours[name] += s.hours
            wages += s.hours * by_name[name].rate
    unfilled = sum(1 for s in shifts if s.id not in rota.assigned)
    # fairness: everyone should get a similar share of the hours they asked for
    shares = [hours[p.name] / p.max_hours for p in staff if p.max_hours > 0]
    mean = sum(shares) / len(shares)
    unfair = sum((x - mean) ** 2 for x in shares)
    return unfilled * 10_000 + unfair * 300 + wages * 0.1


def first_pass(staff, shifts):
    rota = Rota()
    mine = {p.name: [] for p in staff}
    # hardest first: the shifts that fewest people could cover
    order = sorted(shifts, key=lambda s: (sum(p.can_work(s) for p in staff), -s.hours))
    for shift in order:
        options = [p for p in staff if allowed(p, shift, mine[p.name])]
        if not options:
            continue
        # give it to whoever has had the smallest share of their hours so far
        best = min(options, key=lambda p: (sum(s.hours for s in mine[p.name]) / p.max_hours, p.rate))
        rota.assigned[shift.id] = best.name
        mine[best.name].append(shift)
    return rota


def improve(rota, staff, shifts, rounds=4000, seed=1):
    rng = random.Random(seed)
    by_id = {s.id: s for s in shifts}
    best = cost(rota, staff, shifts)

    def their(name, without=None):
        return [by_id[i] for i, n in rota.assigned.items() if n == name and i != without]

    for _ in range(rounds):
        shift = rng.choice(shifts)
        person = rng.choice(staff)
        current = rota.assigned.get(shift.id)
        if current == person.name:
            continue
        if not allowed(person, shift, their(person.name)):
            # try a swap: person takes this shift, and gives one of theirs away
            mine = their(person.name)
            if not mine or current is None:
                continue
            give = rng.choice(mine)
            other = next(p for p in staff if p.name == current)
            if not allowed(person, shift, their(person.name, without=give.id)):
                continue
            if not allowed(other, give, their(other.name, without=shift.id)):
                continue
            rota.assigned[shift.id], rota.assigned[give.id] = person.name, other.name
            new = cost(rota, staff, shifts)
            if new < best:
                best = new
            else:
                rota.assigned[shift.id], rota.assigned[give.id] = other.name, person.name
            continue
        # simple move
        rota.assigned[shift.id] = person.name
        new = cost(rota, staff, shifts)
        if new < best:
            best = new
        elif current is None:
            del rota.assigned[shift.id]
        else:
            rota.assigned[shift.id] = current
    return rota


def why_unfilled(shift, staff, rota, shifts):
    """A short, human reason, so the manager knows what to fix."""
    with_role = [p for p in staff if shift.role in p.roles]
    if not with_role:
        return f"nobody has the role '{shift.role}'"
    free = [p for p in with_role if p.can_work(shift)]
    if not free:
        return f"nobody with the role '{shift.role}' is available then"
    reasons = []
    for p in free:
        mine = rota.shifts_of(p.name, shifts)
        if sum(s.hours for s in mine) + shift.hours > p.max_hours:
            reasons.append(f"{p.name} would go over {p.max_hours:g} hours")
        elif any(s.abs_start < shift.abs_end and shift.abs_start < s.abs_end for s in mine):
            reasons.append(f"{p.name} is already on another shift then")
        elif sum(s.hours for s in mine if s.day == shift.day) + shift.hours > MAX_DAY_HOURS:
            reasons.append(f"{p.name} would work more than {MAX_DAY_HOURS} hours that day")
        elif any(clashes(shift, s) for s in mine):
            reasons.append(f"{p.name} would not get 11 hours of rest")
    return "; ".join(reasons)


def solve(staff, shifts, seed=1, restarts=5):
    """The local search is random, so run it a few times and keep the best."""
    best, best_cost = None, None
    for i in range(restarts):
        rota = improve(first_pass(staff, shifts), staff, shifts, seed=seed + i)
        c = cost(rota, staff, shifts)
        if best is None or c < best_cost:
            best, best_cost = rota, c
    best.unfilled = [s for s in shifts if s.id not in best.assigned]
    return best
