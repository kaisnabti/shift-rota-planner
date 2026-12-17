"""Reading staff and shifts from CSV files."""
import csv
from dataclasses import dataclass, field

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def to_minutes(hhmm):
    h, m = hhmm.strip().split(":")
    return int(h) * 60 + int(m)


def fmt(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@dataclass
class Staff:
    name: str
    roles: set
    max_hours: float
    rate: float
    # day index -> list of (start, end) in minutes
    available: dict = field(default_factory=dict)

    def can_work(self, shift):
        if shift.role not in self.roles:
            return False
        return any(a <= shift.start and shift.end <= b for a, b in self.available.get(shift.day, []))


@dataclass(frozen=True)
class Shift:
    id: int
    day: int          # 0 = Monday
    start: int        # minutes from midnight
    end: int
    role: str

    @property
    def hours(self):
        return (self.end - self.start) / 60

    @property
    def abs_start(self):          # minutes from Monday 00:00
        return self.day * 1440 + self.start

    @property
    def abs_end(self):
        return self.day * 1440 + self.end

    def label(self):
        return f"{DAYS[self.day].title()} {fmt(self.start)}-{fmt(self.end)} {self.role}"


def parse_availability(text):
    out = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        day, hours = part.split()
        a, b = hours.split("-")
        out.setdefault(DAYS.index(day.lower()[:3]), []).append((to_minutes(a), to_minutes(b)))
    return out


def load_staff(path):
    staff = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            staff.append(Staff(
                name=row["name"].strip(),
                roles={r.strip().lower() for r in row["roles"].split(";") if r.strip()},
                max_hours=float(row["max_hours"]),
                rate=float(row["hourly_rate"]),
                available=parse_availability(row["available"]),
            ))
    return staff


def load_shifts(path):
    """One row can ask for several people; each place becomes its own Shift."""
    shifts = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for _ in range(int(row["people"])):
                shifts.append(Shift(
                    id=len(shifts),
                    day=DAYS.index(row["day"].strip().lower()[:3]),
                    start=to_minutes(row["start"]),
                    end=to_minutes(row["end"]),
                    role=row["role"].strip().lower(),
                ))
    return shifts
