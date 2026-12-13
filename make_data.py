"""
make_data.py  -  Writes a small made-up SAMPLE dataset into data_sample/.

The real university data (from the official CS timetable) is in data/ and
is never changed by this file. The sample data is used by the scalability
test, and you can load it from the Data page to compare.

In the sample data teachers are codes (T1, T2, ...).
"""

import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data_sample")      # the real university data lives in data/ and is NOT touched

# teacher_id, available_days (empty = all five days), preferred_time
TEACHERS = [
    ("T1", "", "morning"), ("T2", "", "any"), ("T3", "", "morning"),
    ("T4", "", "any"), ("T5", "Mon,Tue", "morning"),            # T5 is visiting faculty
    ("T6", "", "morning"), ("T7", "", "afternoon"), ("T8", "", "any"),
    ("T9", "", "morning"), ("T10", "", "any"), ("T11", "", "afternoon"),
    ("T12", "Wed,Thu", "any"),                                   # visiting faculty
    ("T13", "", "morning"), ("T14", "", "afternoon"),
    ("T15", "Thu,Fri", "any"),                                   # visiting faculty
]

ROOMS = [
    ("R-101", 60, "Classroom"), ("R-102", 60, "Classroom"), ("R-103", 50, "Classroom"),
    ("R-104", 50, "Classroom"), ("R-201", 45, "Classroom"), ("R-202", 40, "Classroom"),
    ("R-203", 40, "Classroom"), ("Lab-1", 55, "Lab"), ("Lab-2", 50, "Lab"), ("Lab-3", 40, "Lab"),
]

SECTIONS = [("BSCS-1A", 55), ("BSCS-1B", 50), ("BSCS-3A", 48), ("BSCS-3B", 45),
            ("BSCS-5A", 42), ("BSCS-5B", 40), ("BSCS-7A", 35), ("BSCS-7B", 30)]

# semester -> (code, name, lectures per week, labs per week, teacher for section A, teacher for section B)
PLAN = {
    "1": [("CS101", "Programming Fundamentals", 2, 1, "T1", "T1"),
          ("CS102", "Intro to ICT", 1, 1, "T2", "T2"),
          ("MT101", "Calculus", 3, 0, "T3", "T3"),
          ("PH101", "Applied Physics", 2, 0, "T4", "T4"),
          ("EN101", "English Composition", 2, 0, "T5", "T5")],
    "3": [("CS201", "Data Structures", 2, 1, "T6", "T6"),
          ("CS202", "COAL", 2, 1, "T7", "T7"),
          ("CS203", "Discrete Structures", 2, 0, "T8", "T8"),
          ("MT201", "Linear Algebra", 2, 0, "T4", "T9"),
          ("EN201", "Communication Skills", 1, 0, "T5", "T5")],
    "5": [("CS301", "Artificial Intelligence", 2, 1, "T10", "T10"),
          ("CS302", "Computer Networks", 2, 1, "T11", "T11"),
          ("CS303", "Software Engineering", 2, 0, "T12", "T12"),
          ("CS304", "Theory of Automata", 2, 0, "T8", "T9"),
          ("EN301", "Technical Writing", 1, 0, "T2", "T9")],
    "7": [("CS401", "Machine Learning", 2, 1, "T13", "T13"),
          ("CS402", "Information Security", 2, 1, "T14", "T14"),
          ("CS403", "Parallel Computing", 2, 0, "T15", "T15"),
          ("CS404", "Professional Practices", 2, 0, "T12", "T15"),
          ("CS498", "Final Year Project I", 1, 0, "T15", "T15")],
}


def build_rows(scale=1):
    """
    Returns the four tables as lists of rows. scale=1 is the normal dataset;
    scale=2 doubles everything (sections, teachers, rooms) - used by the
    scalability test to see how the algorithms cope with bigger problems.
    """
    teachers, rooms, sections, courses = [], [], [], []
    for k in range(scale):
        tid = lambda t: t if k == 0 else "T%d" % (int(t[1:]) + 15 * k)
        teachers += [(tid(t), days, pref) for t, days, pref in TEACHERS]
        rooms += [(name if k == 0 else "%s/%d" % (name, k + 1), cap, kind) for name, cap, kind in ROOMS]
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[2 * k: 2 * k + 2]
        for sem, size in (("1", (55, 50)), ("3", (48, 45)), ("5", (42, 40)), ("7", (35, 30))):
            for letter, students, teacher_index in zip(letters, size, (4, 5)):
                section = "BSCS-%s%s" % (sem, letter)
                sections.append((section, students))
                for row in PLAN[sem]:
                    courses.append((row[0], row[1], section, tid(row[teacher_index]), row[2], row[3]))
    sections.sort()
    return {"teachers": teachers, "rooms": rooms, "sections": sections, "courses": courses}


HEADERS = {"teachers": ["teacher_id", "available_days", "preferred_time"],
           "rooms": ["room_id", "capacity", "type"],
           "sections": ["section_id", "students"],
           "courses": ["course_code", "course_name", "section", "teacher", "lectures_per_week", "labs_per_week"]}


def build_frames(scale=1):
    """The same tables as pandas DataFrames (all values as text, like a CSV)."""
    import pandas as pd
    return {name: pd.DataFrame(rows, columns=HEADERS[name]).astype(str)
            for name, rows in build_rows(scale).items()}


def write(name, header, rows):
    with open(os.path.join(DATA, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    os.makedirs(DATA, exist_ok=True)
    tables = build_rows(1)
    for name, rows in tables.items():
        write(name + ".csv", HEADERS[name], rows)
    courses = tables["courses"]
    print("Wrote 4 CSV files to", DATA, "-", len(courses), "course offerings,",
          sum(int(c[4]) + int(c[5]) for c in courses), "sessions")


if __name__ == "__main__":
    main()
