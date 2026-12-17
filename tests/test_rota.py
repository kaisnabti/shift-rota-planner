import itertools

from rota import Shift, Staff, load_shifts, load_staff, solve
from rota.solver import MAX_DAY_HOURS, allowed, clashes, cost, Rota


def person(name, roles="floor", max_hours=40, rate=12.71, days=range(7)):
    return Staff(name, set(roles.split(";")), max_hours, rate, {d: [(0, 1439)] for d in days})


def shift(i, day, start, end, role="floor"):
    return Shift(i, day, start * 60, end * 60, role)


def check_rules(rota, staff, shifts):
    """Every hard rule, checked independently of the solver's own code path."""
    by_name = {p.name: p for p in staff}
    for name, p in by_name.items():
        mine = rota.shifts_of(name, shifts)
        assert sum(s.hours for s in mine) <= p.max_hours
        for s in mine:
            assert p.can_work(s)
        for a, b in itertools.combinations(mine, 2):
            assert not clashes(a, b), f"{name}: {a.label()} / {b.label()}"
        for d in range(7):
            assert sum(s.hours for s in mine if s.day == d) <= MAX_DAY_HOURS


def test_example_week_obeys_every_rule():
    staff = load_staff("examples/staff.csv")
    shifts = load_shifts("examples/shifts.csv")
    rota = solve(staff, shifts)
    check_rules(rota, staff, shifts)
    assert len(rota.assigned) + len(rota.unfilled) == len(shifts)


def test_overlapping_shifts_clash():
    assert clashes(shift(0, 0, 9, 13), shift(1, 0, 12, 16))


def test_late_finish_then_early_start_breaks_rest_rule():
    # Friday until 23:00, Saturday from 08:00 is only 9 hours of rest
    assert clashes(shift(0, 4, 17, 23), shift(1, 5, 8, 14))
    assert not clashes(shift(0, 4, 17, 23), shift(1, 5, 10, 16))


def test_double_shift_same_day_is_allowed():
    assert not clashes(shift(0, 5, 11, 17), shift(1, 5, 17, 23))


def test_role_and_availability():
    p = Staff("A", {"bar"}, 40, 13, {4: [(17 * 60, 23 * 60)]})
    assert p.can_work(shift(0, 4, 17, 23, "bar"))
    assert not p.can_work(shift(1, 4, 16, 23, "bar"))      # starts too early
    assert not p.can_work(shift(2, 4, 17, 23, "kitchen"))  # wrong role
    assert not p.can_work(shift(3, 5, 17, 23, "bar"))      # wrong day


def test_weekly_hours_are_respected():
    staff = [person("A", max_hours=10)]
    shifts = [shift(0, 0, 9, 15), shift(1, 2, 9, 15)]
    rota = solve(staff, shifts)
    assert len(rota.assigned) == 1 and len(rota.unfilled) == 1


def test_hours_are_shared_fairly():
    staff = [person("A"), person("B")]
    shifts = [shift(i, d, 9, 17) for i, d in enumerate(range(4))]
    rota = solve(staff, shifts)
    assert len(rota.shifts_of("A", shifts)) == 2 and len(rota.shifts_of("B", shifts)) == 2


def test_cheaper_person_is_used_when_all_else_is_equal():
    staff = [person("Dear", rate=20, max_hours=8), person("Cheap", rate=12, max_hours=8)]
    rota = solve(staff, [shift(0, 0, 9, 17)])
    assert rota.assigned[0] == "Cheap"


def test_matches_the_best_possible_answer_on_a_small_week():
    """Try every possible rota by brute force and compare."""
    staff = [person("A", "floor;bar", 16), person("B", "floor", 12, days=[0, 1, 2]), person("C", "bar", 20)]
    shifts = [shift(0, 0, 9, 15), shift(1, 0, 15, 21, "bar"), shift(2, 1, 9, 15),
              shift(3, 2, 12, 18, "bar"), shift(4, 3, 9, 15), shift(5, 3, 9, 15, "bar")]
    best = None
    for combo in itertools.product([None, "A", "B", "C"], repeat=len(shifts)):
        r = Rota()
        mine = {p.name: [] for p in staff}
        ok = True
        for s, name in zip(shifts, combo):
            if name is None:
                continue
            p = next(x for x in staff if x.name == name)
            if not allowed(p, s, mine[name]):
                ok = False
                break
            mine[name].append(s)
            r.assigned[s.id] = name
        if ok:
            c = cost(r, staff, shifts)
            best = c if best is None else min(best, c)
    found = cost(solve(staff, shifts), staff, shifts)
    assert abs(found - best) < 1e-6
