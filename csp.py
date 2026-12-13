"""
csp.py  -  A general Constraint Satisfaction Problem (CSP) solver.

This file knows NOTHING about timetables or queens. It only knows:
    * variables   - the things we must give a value to
    * domains     - the values each variable is allowed to take
    * neighbors   - which variables are linked by a constraint
    * constraint  - a function that says if two values can live together

Techniques implemented (Russell & Norvig, AIMA 4th ed., Chapter 6):
    * Backtracking search          (the baseline)
    * Forward Checking  (FC)       - remove bad values from neighbours early
    * MRV heuristic                - pick the variable with the fewest values left
    * LCV heuristic                - try the value that hurts neighbours the least
    * AC-3                         - arc consistency pruning before the search
    * Restarts + dom/wdeg          - (with MRV) when the search gets stuck in one corner, start
                                     again and pick the variables that failed most often first
                                     (Boussemart et al., 2004). Big real datasets need this.
"""

import time
from collections import Counter, deque


class CSP:
    """A binary CSP. Sub-classes may override the 'fast' methods for speed."""

    def __init__(self, variables, domains, neighbors, constraint):
        self.variables = list(variables)          # order matters for the baseline
        self.domains = domains                    # {var: list of values}
        self.neighbors = neighbors                # {var: list of other vars}
        self.constraint = constraint              # f(A, a, B, b) -> True if allowed

    # ---- hooks (do nothing here; the timetable uses them to be fast) -------
    def on_assign(self, var, val):
        pass

    def on_unassign(self, var, val):
        pass

    # ---- methods a sub-class may replace with a faster version -------------
    def consistent(self, var, val, assignment):
        """Is var=val allowed together with everything already assigned?"""
        for other in self.neighbors[var]:
            if other in assignment and not self.constraint(var, val, other, assignment[other]):
                return False
        return True

    def conflict_values(self, var, val, other, other_domain):
        """Values of 'other' that become impossible once var=val."""
        return {b for b in other_domain if not self.constraint(var, val, other, b)}

    def revise(self, xi, xj, domains):
        """AC-3 helper: values of xi that have NO partner value in xj."""
        return {a for a in domains[xi]
                if not any(self.constraint(xi, a, xj, b) for b in domains[xj])}

    def lcv_scores(self, var, values, domains, unassigned, counts=None):
        """For each value: how many neighbour values it would rule out.
        counts (optional, kept up to date by the Solver): value -> in how many
        unassigned domains it still appears. Sub-classes may use it to be fast."""
        scores = {}
        for a in values:
            total = 0
            for other in self.neighbors[var]:
                if other in unassigned:
                    total += sum(1 for b in domains[other]
                                 if not self.constraint(var, a, other, b))
            scores[a] = total
        return scores

    def degree(self, var):
        """Used to break MRV ties: more constraints = pick first."""
        return len(self.neighbors[var])

    def nconflicts(self, var, val, assignment):
        """Used by Min-Conflicts: how many assigned neighbours clash with var=val."""
        return sum(1 for other in self.neighbors[var]
                   if other in assignment and other != var
                   and not self.constraint(var, val, other, assignment[other]))


class Stats:
    """Numbers we collect so that algorithms can be compared fairly."""

    def __init__(self):
        self.nodes = 0          # assignments tried
        self.backtracks = 0     # assignments that had to be undone
        self.ac3_removed = 0    # values deleted by AC-3 before the search
        self.time = 0.0         # seconds
        self.solved = False
        self.note = ""          # e.g. "node limit reached"
        self.restarts = 0       # how often the search started again (MRV + restarts only)


class _Stop(Exception):
    """Raised inside the search when a limit is hit or the user presses Stop."""


class _Restart(Exception):
    """Raised inside the search when it has backtracked too much without progress."""


class Solver:
    def __init__(self, csp, fc=False, mrv=False, lcv=False, ac3=False,
                 max_nodes=None, time_limit=None, on_progress=None, should_stop=None,
                 record=None, prefer=None):
        self.csp = csp
        self.fc, self.mrv, self.lcv, self.ac3 = fc, mrv, lcv, ac3
        self.max_nodes = max_nodes
        self.time_limit = time_limit
        self.on_progress = on_progress        # called now and then with Stats
        self.should_stop = should_stop        # function returning True to stop
        self.record = record                  # list -> every step is saved for the live animation
        self.prefer = prefer or {}            # {var: value to try first} (used when re-scheduling)
        self.stats = Stats()
        self._order = {v: i for i, v in enumerate(csp.variables)}
        self.wdeg = Counter()                 # var -> how often it caused a dead end
        self.restarts = mrv                   # restarts only help when the variable order can change
        self._budget = None
        self._vcount = None                   # LCV helper: value -> how many unassigned domains hold it

    def name(self):
        parts = ["Backtracking"]
        if self.fc:
            parts.append("FC")
        if self.mrv:
            parts.append("MRV")
        if self.lcv:
            parts.append("LCV")
        if self.ac3:
            parts.append("AC-3")
        return " + ".join(parts)

    # ------------------------------------------------------------------ main
    def solve(self):
        """Returns {var: value} or None. Details are in self.stats."""
        self._start = time.perf_counter()
        domains = {v: set(self.csp.domains[v]) for v in self.csp.variables}
        assignment = {}
        result = None
        try:
            if all(domains.values()) and (not self.ac3 or self._ac3(domains)):
                start_domains = {v: set(d) for v, d in domains.items()}
                n = len(self.csp.variables)
                self._budget = max(50, n // 5) if self.restarts else None
                while True:
                    self._budget_base = self.stats.backtracks
                    if self.lcv:
                        self._vcount = Counter()
                        for d in domains.values():
                            self._vcount.update(d)
                    try:
                        result = self._backtrack(assignment, domains)
                        break
                    except _Restart:
                        # undo everything, keep what we learned (wdeg), try again with more patience
                        for var, val in list(assignment.items()):
                            self.csp.on_unassign(var, val)
                            if self.record is not None and len(self.record) < 400_000:
                                self.record.append(("U", var, val))
                        assignment.clear()
                        domains = {v: set(d) for v, d in start_domains.items()}
                        self.stats.restarts += 1
                        self._budget = int(self._budget * 1.5)
        except _Stop as stop:
            self.stats.note = str(stop)
            for var, val in list(assignment.items()):   # leave the CSP clean
                self.csp.on_unassign(var, val)
        self.stats.time = time.perf_counter() - self._start
        self.stats.solved = result is not None
        if result is None and not self.stats.note:
            self.stats.note = "no solution exists"
        if result is not None:
            result = dict(result)
            for var, val in result.items():
                self.csp.on_unassign(var, val)
        return result

    # ----------------------------------------------------------------- AC-3
    def _ac3(self, domains):
        """Make every arc consistent. Returns False if a domain becomes empty."""
        queue = deque((xi, xj) for xi in self.csp.variables for xj in self.csp.neighbors[xi])
        while queue:
            xi, xj = queue.popleft()
            removed = self.csp.revise(xi, xj, domains)
            if removed:
                domains[xi] -= removed
                self.stats.ac3_removed += len(removed)
                if not domains[xi]:
                    return False
                for xk in self.csp.neighbors[xi]:
                    if xk != xj:
                        queue.append((xk, xi))
        return True

    # --------------------------------------------------------- backtracking
    def _check_limits(self):
        st = self.stats
        if self.max_nodes and st.nodes >= self.max_nodes:
            raise _Stop("stopped: node limit (%d) reached" % self.max_nodes)
        if st.nodes % 200 == 0:
            if self.time_limit and time.perf_counter() - self._start > self.time_limit:
                raise _Stop("stopped: time limit (%ds) reached" % self.time_limit)
            if self.should_stop and self.should_stop():
                raise _Stop("stopped by user")
            if self.on_progress:
                st.time = time.perf_counter() - self._start
                self.on_progress(st)

    def _select_variable(self, assignment, domains):
        unassigned = [v for v in self.csp.variables if v not in assignment]
        if not self.mrv:
            return unassigned[0]                      # simply the next one
        # MRV: fewest values left (divided by how often the variable failed before, 'dom/wdeg');
        # tie -> most constraints; tie -> file order. Without failures this is plain MRV.
        w = self.wdeg
        return min(unassigned, key=lambda v: (len(domains[v]) / (1 + w[v]), -self.csp.degree(v), self._order[v]))

    def _order_values(self, var, assignment, domains):
        values = sorted(domains[var])
        if self.lcv:
            unassigned = {v for v in self.csp.variables if v not in assignment and v != var}
            scores = self.csp.lcv_scores(var, values, domains, unassigned, counts=self._vcount)
            values.sort(key=lambda a: (scores[a], a))          # least harmful first
        first = self.prefer.get(var)
        if first in domains[var]:                              # keep the old place if possible
            values.remove(first)
            values.insert(0, first)
        return values

    def _backtrack(self, assignment, domains):
        if len(assignment) == len(self.csp.variables):
            return assignment                                  # all done!
        var = self._select_variable(assignment, domains)
        vc = self._vcount
        if vc is not None:
            vc.subtract(domains[var])                          # var is no longer 'unassigned'
        for val in self._order_values(var, assignment, domains):
            # With FC the domain already contains only safe values.
            if not self.fc and not self.csp.consistent(var, val, assignment):
                continue
            self._check_limits()
            assignment[var] = val
            self.csp.on_assign(var, val)
            self.stats.nodes += 1
            if self.record is not None and len(self.record) < 400_000:
                self.record.append(("A", var, val))

            pruned, alive = [], True
            if self.fc:                                        # Forward Checking
                for other in self.csp.neighbors[var]:
                    if other in assignment:
                        continue
                    bad = self.csp.conflict_values(var, val, other, domains[other])
                    if bad:
                        domains[other] -= bad
                        pruned.append((other, bad))
                        if vc is not None:
                            vc.subtract(bad)
                        if not domains[other]:                 # a neighbour has nothing left
                            alive = False
                            self.wdeg[other] += 1
                            self.wdeg[var] += 1
                            break
            if alive:
                result = self._backtrack(assignment, domains)
                if result is not None:
                    return result

            # Undo everything and try the next value.
            for other, bad in pruned:
                domains[other] |= bad
                if vc is not None:
                    vc.update(bad)
            del assignment[var]
            self.csp.on_unassign(var, val)
            self.stats.backtracks += 1
            if self.record is not None and len(self.record) < 400_000:
                self.record.append(("U", var, val))
            if self._budget and self.stats.backtracks - self._budget_base > self._budget:
                raise _Restart()
        if vc is not None:
            vc.update(domains[var])
        return None
