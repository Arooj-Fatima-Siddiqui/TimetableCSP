"""
compare.py  -  Experiments for the "Evaluation" part of the proposal.

    1. run_comparison   - the same data solved by 6 algorithms
    2. run_optimizers   - Hill Climbing vs Simulated Annealing on soft constraints
    3. run_scalability  - what happens when the university is 2x, 3x, 4x bigger

Run this file directly to see all results in the PyCharm console:
    python compare.py
"""

import os

from csp import Solver
from local_search import min_conflicts, simulated_annealing
from timetable import TimetableCSP, TimetableData

# name shown to the user  ->  solver switches ("minconf" = local search)
CONFIGS = [
    ("Plain Backtracking (baseline)", dict()),
    ("BT + Forward Checking", dict(fc=True)),
    ("BT + FC + MRV", dict(fc=True, mrv=True)),
    ("BT + FC + MRV + LCV", dict(fc=True, mrv=True, lcv=True)),
    ("AC-3 + FC + MRV + LCV", dict(fc=True, mrv=True, lcv=True, ac3=True)),
    ("Min-Conflicts (local search)", "minconf"),
]

NODE_LIMIT = 300_000      # safety net so a slow algorithm cannot run forever
TIME_LIMIT = 30           # seconds (the proposal's target)


def solve_with(data, options, should_stop=None, time_limit=TIME_LIMIT, node_limit=NODE_LIMIT, record=None):
    """Returns (csp, assignment or None, stats, algorithm name)."""
    csp = TimetableCSP(data)
    if options == "minconf":
        assignment, stats = min_conflicts(csp, time_limit=time_limit, should_stop=should_stop, record=record)
        stats.backtracks = None                    # local search does not backtrack
        return csp, assignment, stats, "Min-Conflicts (local search)"
    solver = Solver(csp, max_nodes=node_limit, time_limit=time_limit, should_stop=should_stop,
                    record=record, **options)
    assignment = solver.solve()
    return csp, assignment, solver.stats, solver.name()


def run_comparison(data, on_row=None, should_stop=None):
    """Returns a list of dicts, one per algorithm."""
    rows = []
    for name, options in CONFIGS:
        csp, assignment, st, _ = solve_with(data, options, should_stop)
        row = {
            "name": name, "solved": st.solved, "nodes": st.nodes, "backtracks": st.backtracks,
            "time": st.time, "note": st.note, "ac3_removed": st.ac3_removed,
            "violations": csp.hard_violations(assignment) if assignment else None,
            "soft": csp.soft_penalty(assignment) if assignment else None,
        }
        rows.append(row)
        if on_row:
            on_row(row)
        if should_stop and should_stop():
            break
    return rows


def reduction_text(rows):
    """One sentence about objective 2 (at least 50% fewer backtracks)."""
    base = rows[0]
    best = rows[4] if len(rows) > 4 else rows[-1]
    if not best["solved"]:
        return "The heuristic version did not finish, so no comparison is possible."
    if not base["backtracks"]:
        return "The baseline needed 0 backtracks on this data, so there is nothing to reduce."
    cut = 100.0 * (base["backtracks"] - best["backtracks"]) / base["backtracks"]
    more = "" if base["solved"] else " (baseline was stopped early, so the real saving is even larger)"
    return ("Backtracks: %d -> %d  = %.1f%% fewer with heuristics%s. Target was at least 50%%."
            % (base["backtracks"], best["backtracks"], cut, more))


def run_optimizers(data, seeds=5, should_stop=None):
    """
    Starts from the same valid timetable and lowers the soft penalty with
    Hill Climbing, Simulated Annealing, and SA followed by Hill Climbing.
    """
    csp, start, _, _ = solve_with(data, dict(fc=True, mrv=True, lcv=True))
    start_cost = csp.soft_penalty(start)
    results = {"Hill Climbing": [], "Simulated Annealing": [], "SA + Hill Climbing": []}
    curves = {}
    import time
    for seed in range(seeds):
        if should_stop and should_stop():
            break
        hc_hist, sa_hist = [], []
        t = time.perf_counter()
        hc = csp.improve(start, seed=seed, history=hc_hist if seed == 0 else None)
        results["Hill Climbing"].append((csp.soft_penalty(hc), time.perf_counter() - t, csp.hard_violations(hc)))
        t = time.perf_counter()
        sa = simulated_annealing(csp, start, seed=seed, history=sa_hist if seed == 0 else None)
        sa_time = time.perf_counter() - t
        results["Simulated Annealing"].append((csp.soft_penalty(sa), sa_time, csp.hard_violations(sa)))
        t = time.perf_counter()
        both = csp.improve(sa, seed=seed)
        results["SA + Hill Climbing"].append((csp.soft_penalty(both), sa_time + time.perf_counter() - t,
                                              csp.hard_violations(both)))
        if seed == 0:
            curves = {"Hill Climbing": [(0, start_cost)] + hc_hist, "Simulated Annealing": sa_hist}
    rows = []
    for name, runs in results.items():
        if runs:
            costs = [r[0] for r in runs]
            rows.append({"name": name, "runs": len(runs), "start": start_cost, "best": min(costs),
                         "average": sum(costs) / len(costs), "worst": max(costs),
                         "time": sum(r[1] for r in runs) / len(runs),
                         "violations": max(r[2] for r in runs)})
    return {"rows": rows, "curves": curves, "start": start_cost}


SCALE_ALGORITHMS = [
    ("Plain Backtracking", dict()),
    ("BT + FC + MRV", dict(fc=True, mrv=True)),
    ("Min-Conflicts", "minconf"),
]


def run_scalability(scales=(1, 2, 3, 4, 5), on_row=None, should_stop=None, time_limit=15):
    from make_data import build_frames
    rows = []
    for scale in scales:
        data = TimetableData(frames=build_frames(scale))
        for name, options in SCALE_ALGORITHMS:
            if should_stop and should_stop():
                return rows
            csp, assignment, st, _ = solve_with(data, options, should_stop, time_limit=time_limit,
                                                node_limit=100_000)
            row = {"scale": scale, "sessions": len(data.sessions), "name": name, "solved": st.solved,
                   "time": st.time, "nodes": st.nodes, "note": st.note,
                   "violations": csp.hard_violations(assignment) if assignment else None}
            rows.append(row)
            if on_row:
                on_row(row)
    return rows


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    data = TimetableData(os.path.join(here, "data"))
    print(data.summary())
    print("\n1) SEARCH ALGORITHMS")
    print("%-32s %-7s %9s %11s %8s %6s %6s" % ("Algorithm", "Solved", "Nodes", "Backtracks", "Time(s)", "Hard", "Soft"))
    rows = run_comparison(data, on_row=lambda r: print(
        "%-32s %-7s %9d %11s %8.3f %6s %6s  %s" % (
            r["name"], "yes" if r["solved"] else "NO", r["nodes"],
            "-" if r["backtracks"] is None else r["backtracks"], r["time"],
            "-" if r["violations"] is None else r["violations"],
            "-" if r["soft"] is None else r["soft"], r["note"])))
    print(reduction_text(rows))

    print("\n2) SOFT-CONSTRAINT OPTIMIZERS (5 runs each)")
    opt = run_optimizers(data)
    for r in opt["rows"]:
        print("%-22s start %d -> best %d, average %.1f, worst %d, %.2fs, hard violations %d"
              % (r["name"], r["start"], r["best"], r["average"], r["worst"], r["time"], r["violations"]))

    print("\n3) SCALABILITY")
    run_scalability(on_row=lambda r: print("x%d  %4d sessions  %-20s %-6s %7.2fs  %s" % (
        r["scale"], r["sessions"], r["name"], "yes" if r["solved"] else "NO", r["time"], r["note"])))
