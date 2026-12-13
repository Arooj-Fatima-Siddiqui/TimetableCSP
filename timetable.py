"""
timetable.py  -  Turns the university data (CSV files) into a CSP.

Variable : one class session (e.g. "AI lecture #1 of BSCS-5A")
Value    : (day, slot, room)
Hard constraints (must NEVER be broken):
    1. a teacher cannot be in two places at once
    2. a section cannot be in two places at once
    3. a room cannot hold two classes at once
    4. labs only in lab rooms (and lectures only in classrooms)
    5. room capacity >= number of students
    6. a teacher is only scheduled on days he/she is available
    7. a closed room is not used (set by the Reschedule page)
Soft constraints (nice to have, measured by a penalty score, lower = better):
    * fewer free gaps between a section's classes
    * teacher prefers morning / afternoon
    * the same course should not be taught twice to a section on one day

This file also contains the "explainable AI" part: explain() tells in plain
English WHY a class can or cannot be moved to a certain time.
"""

import os
import random
from collections import Counter, defaultdict

import pandas as pd

from csp import CSP, Solver

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
SLOTS = ["09:00-10:00", "10:00-11:00", "11:00-12:00", "12:30-01:30", "01:30-02:30", "02:30-03:30"]
MORNING_SLOTS = {0, 1, 2}

GAP_PENALTY = 2          # per empty slot between two classes of a section
PREF_PENALTY = 1         # per class outside the teacher's preferred time
REPEAT_PENALTY = 3       # per extra class of the same course on the same day

HARD_RULES = ["Teacher clash", "Section clash", "Room clash", "Lab / classroom type",
              "Room capacity", "Teacher availability", "Closed room used"]


class Session:
    def __init__(self, sid, code, name, section, teacher, kind):
        self.id, self.code, self.name = sid, code, name
        self.section, self.teacher, self.kind = section, teacher, kind   # kind: Lecture / Lab

    def label(self):
        return "%s %s (%s)" % (self.name, self.kind, self.section)


class TimetableData:
    """Reads the four CSV files from a folder (or takes ready pandas tables)."""

    def __init__(self, folder=None, frames=None):
        if frames is None:
            read = lambda name: pd.read_csv(os.path.join(folder, name), dtype=str).fillna("")
            frames = {name: read(name + ".csv") for name in ("teachers", "rooms", "sections", "courses")}
        self.folder = folder
        self.frames = frames

        self.rooms = [(r.room_id, int(r.capacity), r.type.strip().lower() == "lab")
                      for r in frames["rooms"].itertuples()]
        self.section_size = {s.section_id: int(s.students) for s in frames["sections"].itertuples()}
        self.teacher_days, self.teacher_pref = {}, {}
        for t in frames["teachers"].itertuples():
            days = [d.strip()[:3].lower() for d in str(t.available_days).split(",") if d.strip()]
            self.teacher_days[t.teacher_id] = ({i for i, d in enumerate(DAYS) if d[:3].lower() in days}
                                               or set(range(len(DAYS))))
            self.teacher_pref[t.teacher_id] = str(t.preferred_time).strip().lower()

        self.sessions = []
        for c in frames["courses"].itertuples():
            for kind, count in (("Lecture", c.lectures_per_week), ("Lab", c.labs_per_week)):
                for _ in range(int(count or 0)):
                    self.sessions.append(Session(len(self.sessions), c.course_code, c.course_name,
                                                 c.section, c.teacher, kind))

        # Changed by the Reschedule page:
        self.room_closed = set()      # room index closed for the whole week
        self.room_blocked = set()     # (day, room index) closed on one day

    def room_index(self, name):
        return [r[0] for r in self.rooms].index(name)

    def summary(self):
        labs = sum(1 for r in self.rooms if r[2])
        return ("%d course offerings, %d teachers, %d sections, %d rooms (%d labs), %d sessions to place"
                % (len(self.frames["courses"]), len(self.teacher_days), len(self.section_size),
                   len(self.rooms), labs, len(self.sessions)))


class TimetableCSP(CSP):
    def __init__(self, data):
        self.data = data
        S = data.sessions
        ids = [s.id for s in S]

        # Unary constraints are applied right here while building the domains.
        domains = {}
        for s in S:
            size = data.section_size.get(s.section, 10 ** 9)
            domains[s.id] = [(d, t, r)
                             for d in sorted(data.teacher_days.get(s.teacher, ()))
                             for t in range(len(SLOTS))
                             for r, (_, cap, is_lab) in enumerate(data.rooms)
                             if is_lab == (s.kind == "Lab") and cap >= size
                             and r not in data.room_closed and (d, r) not in data.room_blocked]

        # "strong" = shares a teacher or a section, so the two may never be at the same time.
        self.strong = {a.id: {b.id for b in S if b.id != a.id and
                              (a.teacher == b.teacher or a.section == b.section)} for a in S}
        neighbors = {i: [j for j in ids if j != i] for i in ids}   # rooms link everybody
        super().__init__(ids, domains, neighbors, self._allowed)
        self.by_section = defaultdict(list)
        for s in S:
            self.by_section[s.section].append(s.id)
        self._busy = Counter()      # how many classes use ("room"/"teacher"/"section", day, slot, who)

    # ------------------------------------------------------- the constraint
    def _allowed(self, a, va, b, vb):
        if va[0] != vb[0] or va[1] != vb[1]:
            return True                       # different time -> never a clash
        if b in self.strong[a]:
            return False                      # same teacher or section at the same time
        return va[2] != vb[2]                 # same time is fine only in different rooms

    # ------------------------------------- fast versions of the CSP methods
    def _facts(self, var, val):
        s = self.data.sessions[var]
        d, t, r = val
        return ("room", d, t, r), ("teacher", d, t, s.teacher), ("section", d, t, s.section)

    def on_assign(self, var, val):
        self._busy.update(self._facts(var, val))

    def on_unassign(self, var, val):
        for f in self._facts(var, val):
            self._busy[f] -= 1
            if self._busy[f] <= 0:
                del self._busy[f]

    def reset_busy(self, assignment=None):
        self._busy = Counter()
        for var, val in (assignment or {}).items():
            self.on_assign(var, val)

    def consistent(self, var, val, assignment):
        return not any(f in self._busy for f in self._facts(var, val))

    def nconflicts(self, var, val, assignment):
        n = sum(self._busy.get(f, 0) for f in self._facts(var, val))
        if assignment.get(var) == val:
            n -= 3                            # do not count the class against itself
        return n

    def conflict_values(self, var, val, other, other_domain):
        if other in self.strong[var]:
            return {v for v in other_domain if v[0] == val[0] and v[1] == val[1]}
        return {val} if val in other_domain else set()

    def revise(self, xi, xj, domains):
        dj = domains[xj]
        if xj in self.strong[xi]:
            times = {(v[0], v[1]) for v in dj}
            if len(times) > 1:
                return set()
            only = next(iter(times))
            return {v for v in domains[xi] if (v[0], v[1]) == only}
        if len(dj) == 1:
            return dj & domains[xi]
        return set()

    def lcv_scores(self, var, values, domains, unassigned, counts=None):
        # strong neighbours (same teacher/section) lose every value at the same time;
        # all other classes lose only the exact same room at the same time.
        time_count, strong_values = Counter(), Counter()
        if counts is None:                    # slow way: look at every other class
            counts = Counter()
            for other in unassigned:
                counts.update(domains[other])
        for other in self.strong[var]:
            if other in unassigned:
                time_count.update((v[0], v[1]) for v in domains[other])
                strong_values.update(domains[other])
        return {v: time_count[(v[0], v[1])] + counts[v] - strong_values[v] for v in values}

    def degree(self, var):
        return len(self.strong[var])

    # ------------------------------------------------------------- checking
    def diagnose(self):
        """Plain-English reasons why the data can never produce a timetable."""
        data, problems = self.data, []
        for s in data.sessions:
            if s.section not in data.section_size:
                problems.append("%s: section '%s' is not in sections.csv" % (s.label(), s.section))
            elif s.teacher not in data.teacher_days:
                problems.append("%s: teacher '%s' is not in teachers.csv" % (s.label(), s.teacher))
            elif not data.teacher_days[s.teacher]:
                problems.append("Teacher %s is not available on any day" % s.teacher)
            elif not self.domains[s.id]:
                problems.append("%s: no open %s is big enough for %d students"
                                % (s.label(), "lab" if s.kind == "Lab" else "classroom",
                                   data.section_size[s.section]))
        per_day = len(SLOTS)
        for teacher, n in Counter(s.teacher for s in data.sessions).items():
            free = len(data.teacher_days.get(teacher, DAYS)) * per_day
            if n > free:
                problems.append("Teacher %s has %d sessions but is only available for %d slots" % (teacher, n, free))
        for section, n in Counter(s.section for s in data.sessions).items():
            if n > len(DAYS) * per_day:
                problems.append("Section %s has %d sessions but the week has only %d slots"
                                % (section, n, len(DAYS) * per_day))
        return list(dict.fromkeys(problems))      # same message only once

    def hard_report(self, assignment):
        """[(rule name, number of times it is broken)] - every number should be 0."""
        data = self.data
        counts = dict.fromkeys(HARD_RULES, 0)
        seen = Counter()
        for var, (d, t, r) in assignment.items():
            s = data.sessions[var]
            _, cap, is_lab = data.rooms[r]
            if is_lab != (s.kind == "Lab"):
                counts["Lab / classroom type"] += 1
            if cap < data.section_size.get(s.section, 0):
                counts["Room capacity"] += 1
            if d not in data.teacher_days.get(s.teacher, ()):
                counts["Teacher availability"] += 1
            if r in data.room_closed or (d, r) in data.room_blocked:
                counts["Closed room used"] += 1
            seen.update(self._facts(var, (d, t, r)))
        names = {"room": "Room clash", "teacher": "Teacher clash", "section": "Section clash"}
        for fact, n in seen.items():
            if n > 1:
                counts[names[fact[0]]] += n - 1
        return list(counts.items())

    def hard_violations(self, assignment):
        """Total number of broken hard rules. The target is 0."""
        return sum(n for _, n in self.hard_report(assignment))

    # ------------------------------------------------------ soft constraints
    def _section_parts(self, section_items):
        """section_items: list of (session, value) for ONE section -> (gaps, repeats)."""
        gaps = repeats = 0
        by_day = defaultdict(list)
        for s, v in section_items:
            by_day[v[0]].append((v[1], s.code, s.kind))
        for items in by_day.values():
            slots = [i[0] for i in items]
            gaps += max(slots) - min(slots) + 1 - len(set(slots))
            lectures = Counter(code for _, code, kind in items if kind == "Lecture")
            repeats += sum(n - 1 for n in lectures.values())
        return gaps, repeats

    def _pref_miss(self, s, v):
        pref = self.data.teacher_pref.get(s.teacher, "")
        if pref == "morning" and v[1] not in MORNING_SLOTS:
            return 1
        if pref == "afternoon" and v[1] in MORNING_SLOTS:
            return 1
        return 0

    def soft_breakdown(self, assignment):
        S = self.data.sessions
        by_section = defaultdict(list)
        for var, val in assignment.items():
            by_section[S[var].section].append((S[var], val))
        gaps = repeats = 0
        for items in by_section.values():
            g, r = self._section_parts(items)
            gaps, repeats = gaps + g, repeats + r
        prefs = sum(self._pref_miss(S[var], val) for var, val in assignment.items())
        return {"gaps": gaps, "preference": prefs, "repeats": repeats,
                "penalty": GAP_PENALTY * gaps + PREF_PENALTY * prefs + REPEAT_PENALTY * repeats}

    def soft_penalty(self, assignment):
        return self.soft_breakdown(assignment)["penalty"]

    def local_cost(self, var, val, assignment):
        """Soft penalty of var's section (+ var's preference) if var were at val."""
        S = self.data.sessions
        items = [(S[o], val if o == var else assignment[o])
                 for o in self.by_section[S[var].section] if o in assignment or o == var]
        g, r = self._section_parts(items)
        return GAP_PENALTY * g + REPEAT_PENALTY * r + PREF_PENALTY * self._pref_miss(S[var], val)

    def improve(self, assignment, max_passes=30, seed=1, should_stop=None, history=None):
        """
        Hill climbing (local search). Move one session at a time to the place
        that lowers the soft penalty most, WITHOUT ever breaking a hard rule.
        Stops when a full pass finds nothing better (a local optimum).
        """
        rng = random.Random(seed)
        assignment = dict(assignment)
        self.reset_busy(assignment)
        total = self.soft_penalty(assignment)
        order = list(assignment)
        step = 0
        for _ in range(max_passes):
            changed = False
            rng.shuffle(order)
            for var in order:
                if should_stop and should_stop():
                    break
                old = assignment[var]
                self.on_unassign(var, old)
                old_cost = self.local_cost(var, old, assignment)
                best, best_cost = old, old_cost
                for val in self.domains[var]:
                    if self.consistent(var, val, assignment):
                        c = self.local_cost(var, val, assignment)
                        if c < best_cost:
                            best, best_cost = val, c
                assignment[var] = best
                self.on_assign(var, best)
                total += best_cost - old_cost
                changed = changed or best != old
                step += 1
                if history is not None:
                    history.append((step, total))
            if not changed:
                break
        self.reset_busy()
        return assignment

    # ---------------------------------------------------- explainable AI
    def explain(self, var, day, slot, assignment):
        """
        Can session 'var' move to (day, slot)?
        Returns (ok, room_index, reasons, soft_change).
        reasons = list of plain-English sentences when ok is False.
        """
        data, S = self.data, self.data.sessions
        s = S[var]
        occupant = {}
        for o, val in assignment.items():
            if o != var:
                for f in self._facts(o, val):
                    occupant[f] = o
        reasons = []
        if day not in data.teacher_days.get(s.teacher, ()):
            reasons.append("Teacher %s is not available on %s." % (s.teacher, DAYS[day]))
        o = occupant.get(("teacher", day, slot, s.teacher))
        if o is not None:
            reasons.append("Teacher %s is already teaching %s to %s at this time."
                           % (s.teacher, S[o].name, S[o].section))
        o = occupant.get(("section", day, slot, s.section))
        if o is not None:
            reasons.append("Section %s already has %s (%s) at this time." % (s.section, S[o].name, S[o].teacher))
        want_lab = s.kind == "Lab"
        kind = "lab" if want_lab else "classroom"
        size = data.section_size.get(s.section, 0)
        suitable = [r for r, (_, cap, is_lab) in enumerate(data.rooms) if is_lab == want_lab and cap >= size]
        usable = [r for r in suitable if r not in data.room_closed and (day, r) not in data.room_blocked]
        free = [r for r in usable if ("room", day, slot, r) not in occupant]
        if not suitable:
            reasons.append("No %s has %d seats." % (kind, size))
        elif not usable:
            reasons.append("Every %s big enough is closed on %s." % (kind, DAYS[day]))
        elif not free:
            taken = ", ".join("%s (%s)" % (data.rooms[r][0], S[occupant[("room", day, slot, r)]].section)
                              for r in usable[:4])
            reasons.append("All %d %ss with %d+ seats are taken: %s." % (len(usable), kind, size, taken))
        if reasons:
            return False, None, reasons, None
        current = assignment.get(var)
        if current and current[2] in free:
            room = current[2]                                       # keep the same room if possible
        else:
            room = min(free, key=lambda r: (data.rooms[r][1], r))   # best fit: smallest room that fits
        change = None
        if current:
            change = self.local_cost(var, (day, slot, room), assignment) - self.local_cost(var, current, assignment)
        return True, room, [], change

    # ---------------------------------------------------- dashboard numbers
    def analytics(self, assignment):
        data, S = self.data, self.data.sessions
        room_day = [[0] * len(DAYS) for _ in data.rooms]
        teacher_load = Counter()
        day_load = Counter()
        for var, (d, t, r) in assignment.items():
            room_day[r][d] += 1
            teacher_load[S[var].teacher] += 1
            day_load[d] += 1
        open_slots = sum(1 for r in range(len(data.rooms)) for d in range(len(DAYS))
                         if r not in data.room_closed and (d, r) not in data.room_blocked) * len(SLOTS)
        busiest_room = max(range(len(data.rooms)), key=lambda r: sum(room_day[r]))
        lab_rooms = [r for r, room in enumerate(data.rooms) if room[2]]
        lab_used = sum(sum(room_day[r]) for r in lab_rooms)
        return {
            "room_day": room_day,
            "teacher_load": teacher_load,
            "day_load": day_load,
            "utilisation": 100.0 * len(assignment) / max(1, open_slots),
            "busiest_room": (data.rooms[busiest_room][0], 100.0 * sum(room_day[busiest_room]) / (len(DAYS) * len(SLOTS))),
            "lab_free": len(lab_rooms) * len(DAYS) * len(SLOTS) - lab_used,
        }


def solve_timetable(csp, improve=True, **solver_options):
    """Convenience helper: returns (assignment or None, solver)."""
    solver = Solver(csp, **solver_options)
    assignment = solver.solve()
    if assignment and improve:
        assignment = csp.improve(assignment, should_stop=solver_options.get("should_stop"))
    return assignment, solver


def grid_for(data, assignment, view, name, with_var=False):
    """
    Builds a 5 x 6 table of text for one section, teacher or room.
    view is "Section", "Teacher" or "Room". Returns {(day, slot): (text, course_code)}
    (or (text, course_code, var) when with_var=True).
    """
    grid = {}
    for var, (d, t, r) in assignment.items():
        s = data.sessions[var]
        room = data.rooms[r][0]
        tag = " [Lab]" if s.kind == "Lab" and not s.name.rstrip().lower().endswith("lab") else ""
        if view == "Section" and s.section == name:
            text = "%s%s\n%s | %s" % (s.name, tag, s.teacher, room)
        elif view == "Teacher" and s.teacher == name:
            text = "%s%s\n%s | %s" % (s.name, tag, s.section, room)
        elif view == "Room" and room == name:
            text = "%s%s\n%s | %s" % (s.name, tag, s.section, s.teacher)
        else:
            continue
        grid[(d, t)] = (text, s.code, var) if with_var else (text, s.code)
    return grid


def names_for(data, view):
    if view == "Section":
        return sorted(data.section_size)
    if view == "Teacher":
        return sorted(data.teacher_days, key=lambda t: (len(t), t))
    return [r[0] for r in data.rooms]
