# Timetable AI - University Timetable Allocation using Constraint Satisfaction

AI semester project - BSCS F24-A, Air University.

The program places 227 class sessions of 12 sections into a week (5 days x 6 slots, 26 rooms) so that no
teacher, section or room is ever in two places at once, then improves the timetable,
explains its decisions, and repairs it when something changes.

## How to run it in PyCharm

1. Unzip the folder. In PyCharm choose **File > Open** and pick the `TimetableCSP` folder.
2. Right-click **main.py** and choose **Run 'main'**.
   The first time, it installs pandas, openpyxl, reportlab and matplotlib by itself
   (needs internet, takes 1-2 minutes). After that the app window opens.

Without the window: run `compare.py` (prints all experiments) or `queens.py`.

## Features

| Page | What it shows |
|------|---------------|
| **Dashboard** | KPI cards, a check of all 7 hard constraints, the soft penalty breakdown, a room-usage heatmap, teacher workload, and short insights |
| **Generate** | Pick backtracking (+ FC, MRV, LCV, AC-3) or Min-Conflicts, plus an optimizer. **Watch the search live**: every placement and every backtrack (red flash) is animated |
| **Timetable** | View by section, teacher or room. Click a class: green slots show where it may move (with the soft-penalty change), red slots are not allowed. **Click a red slot and the AI explains why** in plain English. Move classes, undo, and export to Excel or PDF |
| **Reschedule** | "Mam Atka is absent on Monday" or "Room LabB102 is closed". The AI **repairs** the timetable and moves as few classes as possible (3-level strategy), with a list of what moved |
| **Compare** | 3 experiments with tables and charts: search algorithms, Hill Climbing vs Simulated Annealing, and a scalability test (1x to 5x bigger university) |
| **N-Queens test** | The same solver tested on N-Queens (finds all 92 solutions for N=8); Min-Conflicts solves N=1000 |
| **Data** | The CSV data; edit it in Excel and reload |

The sidebar also has a **Dark mode** button.

## Animations and pictures

- Animated splash screen when the app starts (a small calendar fills up).
- Sidebar icons, a logo, and a bar that slides to the active page; pages slide in.
- Dashboard numbers count up from 0; timetable cells appear in a wave.
- Confetti and a small pop-up message (toast) when a timetable is ready.
- A spinner in the status bar while the AI is working.
- On the N-Queens page the queens fall onto the board one by one (for N up to 16).

All pictures are in `assets/`. They are original drawings made by `make_assets.py`
(with the Pillow library, which is installed together with matplotlib), so there is no copyright issue.
The animation helpers are in `ui/anim.py` and the splash screen in `ui/splash.py`.

## AI techniques used (Russell & Norvig, AIMA 4th ed.)

| Technique | Where | Chapter |
|-----------|-------|---------|
| Backtracking search | `csp.py` | 6.3 |
| Forward Checking, MRV, LCV, degree tie-break | `csp.py` | 6.3 |
| AC-3 arc consistency | `csp.py` | 6.2 |
| Min-Conflicts local search | `local_search.py` | 6.4 |
| Hill Climbing | `timetable.py` (`improve`) | 4.1 |
| Simulated Annealing | `local_search.py` | 4.1 |
| Dynamic CSP repair (minimal change) | `reschedule.py` | 6 |
| Explanation of constraint violations | `timetable.py` (`explain`) | - |

## Files

| File | Job |
|------|-----|
| `main.py` | Start here. Installs missing libraries, opens the app. |
| `csp.py` | General CSP solver: backtracking, FC, MRV, LCV, AC-3. Works for any CSP. |
| `local_search.py` | Min-Conflicts and Simulated Annealing. |
| `timetable.py` | The timetable CSP: data loading, hard and soft constraints, Hill Climbing, explanations, analytics. |
| `reschedule.py` | Absent teacher / closed room events and the minimal-change repair. |
| `queens.py` | N-Queens, used to prove the solver is correct. |
| `compare.py` | The 3 experiments. |
| `exporter.py` | Excel and PDF export (per section, teacher and room). |
| `make_data.py` | Creates the made-up sample data in `data_sample/` (and bigger ones for the scalability test). |
| `ui/` | The GUI: `app.py` (window, sidebar, theme), `pages.py` (7 pages), `widgets.py`, `charts.py`, `theme.py`, `anim.py` (animations), `splash.py`. |
| `assets/`, `make_assets.py` | The pictures (icons, logo, illustrations, chess queen) and the script that draws them. |
| `data/` | The real data: `courses.csv`, `teachers.csv`, `rooms.csv`, `sections.csv`. |

## The CSP model

- **Variable**: one class session (for example "AI lecture 1 of BSCS-5A").
- **Domain**: every allowed (day, slot, room).
- **Hard constraints**: no teacher, section or room clash; labs only in labs (lectures only in
  classrooms); room capacity >= section size; teachers only on their available days; closed rooms not used.
- **Soft constraints** (penalty, lower is better): free gap between a section's classes (2 each),
  class outside the teacher's preferred time (1), same course twice on one day (3).

## The data (`data/`)

Taken from the official CS department timetable (Fall 2026 semester):

- **12 sections**: BSCS-F24-A, BSCS-F24-B, BSSE-F24, BSCYS-F24, and the same four for F25 and F26.
- **114 course offerings, 45 teachers, 227 weekly sessions**, with the real course names, codes and teachers.
- **26 rooms** (17 classrooms, 9 labs) with the real room names.

What is assumed, because the timetable PDF does not say it:

- Every section has 45 students and every room 50 seats.
- A teacher's available days are the days he/she teaches in the official timetable; "morning"
  or "afternoon" preference is set when at least 70% of his/her classes are in that half of the day.
- A lab is one slot in this model (in the real timetable a lab is 2-3 hours in a row).
- BSCYS has A and B sections in the PDF; section A is used. Advisory classes are left out.

`data_sample/` holds a small made-up dataset (90 sessions, teachers T1-T15). It is tighter, so plain
backtracking struggles on it. Load it from the Data page to show that.

## Results (measured)

**Real data, 227 sessions**

| Algorithm | Nodes | Backtracks | Time | Hard violations |
|-----------|------:|-----------:|-----:|----------------:|
| Plain backtracking (baseline) | 227 | 0 | 0.03 s | 0 |
| BT + Forward Checking | 227 | 0 | 0.08 s | 0 |
| BT + FC + MRV | 227 | 0 | 0.06 s | 0 |
| BT + FC + MRV + LCV | 227 | 0 | 0.63 s | 0 |
| AC-3 + FC + MRV + LCV | 227 | 0 | 0.85 s | 0 |
| Min-Conflicts | 3 repair steps | - | 0.05 s | 0 |

Soft penalty (5 runs, start 278): Hill Climbing about 65, Simulated Annealing about 57,
SA + Hill Climbing about 55.

**Sample data, 90 sessions (`data_sample/`)**: plain backtracking needs 1923 backtracks,
BT + FC + MRV needs 0.

**Scalability** (sample data made 1x to 5x bigger): plain backtracking gives up at 180 sessions
and above (100,000-node limit); BT + FC + MRV solves 450 sessions in about 0.35 s.

**N-Queens**: all 92 solutions for N=8; Min-Conflicts solves N=1000 in about 0.15 s.

Times change a little on every computer.

## Things to say honestly in the report

- On the real data even plain backtracking needs 0 backtracks: there are many rooms and free slots,
  so the problem is easy. The "at least 50% fewer backtracks" objective is shown on the tighter
  sample data (1923 -> 0) and in the scalability test, not on the real data.
- Forward Checking alone did not reduce backtracks on the sample data; MRV is what removed them.
- AC-3 removes 0 values because room type, capacity and availability are already applied when the
  domains are built.
- LCV and AC-3 make the search slower here (0.6-0.9 s) without saving any backtracks.
- "Teacher only on available days" is a hard rule added to the proposal's list.

## Suggested demo (5 minutes)

1. **Generate**: untick all heuristics and watch plain backtracking (red flashes = backtracks),
   then tick them all and press Generate again.
2. **Dashboard**: all 7 hard constraints are 0, and the soft penalty went from 278 to about 55.
3. **Timetable**: click a class, click a red slot, and read the explanation. Move a class to a green slot.
4. **Reschedule**: "Mam Atka is absent on Monday", then show which classes moved.
5. **Compare**: show the scalability chart, and **N-Queens** with N = 1000.
