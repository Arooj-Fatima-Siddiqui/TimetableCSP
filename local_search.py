"""
local_search.py  -  Local search algorithms (AIMA Chapter 4 and 6.4).

Backtracking builds a timetable ONE class at a time and goes back when stuck.
Local search works differently: it starts with a COMPLETE (maybe bad)
timetable and keeps making small changes to make it better.

    * Min-Conflicts       - fixes HARD constraints. Pick a class that clashes,
                            move it to the place with the fewest clashes.
                            Very famous because it solves 1,000,000-Queens fast.
    * Simulated Annealing - improves SOFT constraints. Like hill climbing, but
                            it sometimes accepts a WORSE move (more often at the
                            start when it is "hot"), so it can escape local optima.
"""

import math
import random
import time

from csp import Stats


def _best_value(csp, var, assignment, rng):
    """The value with the fewest conflicts (random choice when there is a tie)."""
    best, best_n = [], None
    for val in csp.domains[var]:
        n = csp.nconflicts(var, val, assignment)
        if best_n is None or n < best_n:
            best, best_n = [val], n
        elif n == best_n:
            best.append(val)
    return rng.choice(best)


def min_conflicts(csp, max_steps=50_000, seed=0, time_limit=30, should_stop=None, record=None):
    """Returns (assignment or None, Stats). Stats.nodes = number of repair steps."""
    rng = random.Random(seed)
    stats = Stats()
    start = time.perf_counter()
    assignment = {}

    def put(var, val):
        assignment[var] = val
        csp.on_assign(var, val)
        if record is not None and len(record) < 400_000:
            record.append(("A", var, val))

    def take(var):
        val = assignment.pop(var)
        csp.on_unassign(var, val)
        if record is not None and len(record) < 400_000:
            record.append(("U", var, val))
        return val

    # 1. Greedy start: every class goes to its least-conflicting place.
    order = list(csp.variables)
    rng.shuffle(order)
    for var in order:
        if not csp.domains[var]:
            stats.note = "no solution exists"
            break
        put(var, _best_value(csp, var, assignment, rng))

    # 2. Repair loop.
    solved = stats.note == ""
    if solved:
        solved = False
        for step in range(max_steps):
            conflicted = [v for v in csp.variables if csp.nconflicts(v, assignment[v], assignment) > 0]
            if not conflicted:
                solved = True
                break
            if (step % 50 == 0) and ((should_stop and should_stop()) or time.perf_counter() - start > time_limit):
                stats.note = "stopped"
                break
            var = rng.choice(conflicted)
            take(var)
            put(var, _best_value(csp, var, assignment, rng))
            stats.nodes += 1
        else:
            stats.note = "step limit reached"

    for var, val in assignment.items():          # leave the CSP clean
        csp.on_unassign(var, val)
    stats.time = time.perf_counter() - start
    stats.solved = solved
    return (dict(assignment) if solved else None), stats


def simulated_annealing(csp, assignment, steps=20_000, t_start=4.0, t_end=0.05, seed=1,
                        should_stop=None, history=None, history_offset=0):
    """
    Lowers the soft penalty of a valid timetable. Hard rules are never broken
    because a move is only tried if the new place is free.
    Returns the BEST timetable seen.
    """
    rng = random.Random(seed)
    assignment = dict(assignment)
    csp.reset_busy(assignment)
    variables = list(assignment)
    cost = csp.soft_penalty(assignment)
    best, best_cost = dict(assignment), cost
    for i in range(steps):
        if i % 500 == 0 and should_stop and should_stop():
            break
        temperature = t_start * (t_end / t_start) ** (i / steps)       # slowly "cools down"
        var = rng.choice(variables)
        old = assignment[var]
        new = rng.choice(csp.domains[var])
        csp.on_unassign(var, old)
        if new == old or not csp.consistent(var, new, assignment):
            csp.on_assign(var, old)
            continue
        delta = csp.local_cost(var, new, assignment) - csp.local_cost(var, old, assignment)
        if delta <= 0 or rng.random() < math.exp(-delta / temperature):
            assignment[var] = new                                     # accept the move
            csp.on_assign(var, new)
            cost += delta
            if cost < best_cost:
                best, best_cost = dict(assignment), cost
        else:
            csp.on_assign(var, old)                                   # reject it
        if history is not None and i % 100 == 0:
            history.append((history_offset + i, cost))
    csp.reset_busy()
    return best
