"""
reschedule.py  -  Smart re-scheduling (a "dynamic CSP").

Real life: the timetable is published, then something changes -
a teacher is absent on Wednesday, or a room is closed for repairs.
Making a brand-new timetable would confuse everybody, so the AI repairs
the old one and moves AS FEW classes as possible.

Repair strategy (3 levels, stops at the first that works):
    Level 1  only the affected classes may move, all others stay fixed
    Level 2  also the classes of the same teachers / sections may move
    Level 3  every class may move (but each one prefers its old place)
"""

import copy

from csp import Solver
from timetable import DAYS, TimetableCSP

EVENT_TYPES = ["Teacher is absent on a day", "Room is closed on a day", "Room is closed all week"]


def apply_event(data, kind, who, day=None):
    """Returns (new_data, description). The old data is not changed."""
    new = copy.deepcopy(data)
    if kind == EVENT_TYPES[0]:
        new.teacher_days[who] = set(new.teacher_days[who]) - {day}
        text = "Teacher %s is absent on %s" % (who, DAYS[day])
    elif kind == EVENT_TYPES[1]:
        new.room_blocked.add((day, new.room_index(who)))
        text = "Room %s is closed on %s" % (who, DAYS[day])
    else:
        new.room_closed.add(new.room_index(who))
        text = "Room %s is closed all week" % who
    return new, text


def repair(new_data, assignment, should_stop=None):
    """
    Returns a dict with: assignment (or None), moved (list of vars),
    affected (list of vars), level (1-3), message.
    """
    base = TimetableCSP(new_data)
    affected = [v for v, val in assignment.items() if val not in set(base.domains[v])]
    result = {"assignment": dict(assignment), "moved": [], "affected": affected, "level": 0}
    if not affected:
        result["message"] = "No class was affected, so nothing had to move."
        return result
    problems = base.diagnose()
    if problems:
        result.update(assignment=None, message="Impossible: " + problems[0])
        return result

    S = new_data.sessions
    teachers = {S[v].teacher for v in affected}
    sections = {S[v].section for v in affected}
    levels = [
        set(affected),
        {v for v in assignment if S[v].teacher in teachers or S[v].section in sections},
        set(assignment),
    ]
    for level, free in enumerate(levels, start=1):
        csp = TimetableCSP(new_data)
        for v in csp.variables:
            if v not in free:
                csp.domains[v] = [assignment[v]]          # this class must stay where it is
        solver = Solver(csp, fc=True, mrv=True, max_nodes=200_000, time_limit=20,
                        should_stop=should_stop, prefer=assignment)
        new_assignment = solver.solve()
        if new_assignment:
            moved = [v for v in new_assignment if new_assignment[v] != assignment[v]]
            result.update(assignment=new_assignment, moved=moved, level=level,
                          message="Repaired at level %d: %d class(es) affected, %d class(es) moved, "
                                  "all other %d classes stayed in place."
                                  % (level, len(affected), len(moved), len(assignment) - len(moved)))
            return result
    result.update(assignment=None, message="No valid timetable exists after this change.")
    return result
