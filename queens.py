"""
queens.py  -  The N-Queens puzzle, used to PROVE the solver in csp.py works
before we trust it with the timetable.

Variable  = a column of the board
Value     = the row where that column's queen sits
Constraint= two queens may not share a row or a diagonal

Backtracking becomes very slow for big N, but Min-Conflicts (local search)
solves even 1000-Queens in about a second - a classic result from AIMA.
"""

from csp import CSP, Solver
from local_search import min_conflicts


def queens_ok(col1, row1, col2, row2):
    return row1 != row2 and abs(row1 - row2) != abs(col1 - col2)


class QueensCSP(CSP):
    """Keeps counters of queens per row and diagonal so checks are instant."""

    def __init__(self, n):
        cols = list(range(n))
        neighbors = {c: [o for o in cols if o != c] for c in cols} if n <= 60 else {c: [] for c in cols}
        super().__init__(cols, {c: list(range(n)) for c in cols}, neighbors, queens_ok)
        self.n = n
        self.rows, self.diag1, self.diag2 = [0] * n, [0] * (2 * n), [0] * (2 * n)

    def on_assign(self, c, r):
        self.rows[r] += 1
        self.diag1[r + c] += 1
        self.diag2[r - c + self.n] += 1

    def on_unassign(self, c, r):
        self.rows[r] -= 1
        self.diag1[r + c] -= 1
        self.diag2[r - c + self.n] -= 1

    def consistent(self, c, r, assignment):
        return self.rows[r] == 0 and self.diag1[r + c] == 0 and self.diag2[r - c + self.n] == 0

    def nconflicts(self, c, r, assignment):
        n = self.rows[r] + self.diag1[r + c] + self.diag2[r - c + self.n]
        return n - 3 if assignment.get(c) == r else n


def make_queens(n=8):
    return QueensCSP(n)


def is_valid(solution):
    n = len(solution)
    rows = set(solution.values())
    d1 = {r + c for c, r in solution.items()}
    d2 = {r - c for c, r in solution.items()}
    return len(rows) == len(d1) == len(d2) == n


def count_all_solutions(n=8):
    """Counts every solution. For n=8 the famous answer is 92."""
    def place(col, rows):
        if col == n:
            return 1
        return sum(place(col + 1, rows + [r]) for r in range(n)
                   if all(queens_ok(col, r, c, rows[c]) for c in range(col)))
    return place(0, [])


def solve_queens(n=8, **options):
    """options: fc, mrv, lcv, ac3 (True/False). Returns (solution, stats, name)."""
    solver = Solver(make_queens(n), max_nodes=2_000_000, time_limit=20, **options)
    solution = solver.solve()
    return solution, solver.stats, solver.name()


def solve_queens_min_conflicts(n=8, seed=0):
    solution, stats = min_conflicts(make_queens(n), max_steps=100_000, seed=seed, time_limit=30)
    return solution, stats, "Min-Conflicts (local search)"


if __name__ == "__main__":
    print("8-Queens has", count_all_solutions(8), "solutions (expected 92)")
    for opts in ({}, {"fc": True}, {"fc": True, "mrv": True}, {"fc": True, "mrv": True, "lcv": True, "ac3": True}):
        sol, st, name = solve_queens(8, **opts)
        print("%-38s valid=%s nodes=%d backtracks=%d" % (name, is_valid(sol), st.nodes, st.backtracks))
    for n in (8, 100, 1000):
        sol, st, name = solve_queens_min_conflicts(n)
        print("%-38s N=%-5d valid=%s steps=%d time=%.2fs" % (name, n, sol is not None and is_valid(sol), st.nodes, st.time))
