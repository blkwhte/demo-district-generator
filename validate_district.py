#!/usr/bin/env python3
"""Validate a Clever Demo District Generator output folder.

Usage: python validate_district.py <folder_with_csvs> [--report PATH | --ignore-report]

Expects schools, staff, teachers, sections, students, enrollments CSVs
(file names may have any prefix, e.g. "students.csv" or "abc-students.csv").

Edge-case aware: the generator writes `<District>_edge_cases_report.txt` next to the
`<District>_Data` / `<District>_Day_N` folders whenever edge cases are enabled. This script
finds that report (or takes --report PATH), reads which students, sections, teachers and staff
were deliberately planted, and leaves those out of every baseline check. With edge cases ON the
baseline checks must therefore still be OK, and the planted edge cases are reported separately
(with a cross-check that the planted data really exists). With no report found, the dataset is
treated as clean and every check must be OK. --ignore-report forces that strict mode.
"""
import csv, collections, glob, os, re, sys

args = sys.argv[1:]
if not args or args[0].startswith("--"):
    sys.exit(__doc__)
folder = args[0]
report_path, ignore_report = None, False
if "--report" in args:
    report_path = args[args.index("--report") + 1]
ignore_report = "--ignore-report" in args


def load(kind):
    hits = glob.glob(os.path.join(folder, f"*{kind}.csv"))
    if not hits:
        sys.exit(f"missing {kind}.csv in {folder}")
    with open(hits[0], newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


S, ST, T, SE, SU, E = (load(k) for k in
    ("schools", "staff", "teachers", "sections", "students", "enrollments"))


# ------------------------------------------------------------------
# Planted edge cases, read from the generator's edge-case report
# ------------------------------------------------------------------
def find_report():
    if report_path:
        return report_path
    parts = os.path.abspath(folder).split(os.sep)
    prefix = next((re.sub(r"_(Data|Day_\d)$", "", p) for p in reversed(parts) if re.search(r"_(Data|Day_\d)$", p)), None)
    found = []
    d = os.path.abspath(folder)
    for _ in range(4):
        found += glob.glob(os.path.join(d, "*edge_cases_report.txt"))
        d = os.path.dirname(d)
    if prefix:
        exact = [f for f in found if os.path.basename(f) == f"{prefix}_edge_cases_report.txt"]
        if exact:
            return exact[0]
    return found[0] if len(set(found)) == 1 else None


planted = collections.OrderedDict()      # "Scenario N (label)" -> [item lines]
rep_file = None if ignore_report else find_report()
if rep_file and os.path.exists(rep_file):
    cur = None
    for line in open(rep_file, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("Scenario "):
            cur = line.rstrip(":")
            planted[cur] = []
        elif cur and line.startswith("  - "):
            planted[cur].append(line[4:])


def scen(n):
    """Items the report lists for scenario number n."""
    for k, v in planted.items():
        if k.startswith(f"Scenario {n} "):
            return v
    return []


stu_ids = {r["Student_id"] for r in SU}
sec_ids = {r["Section_id"] for r in SE}
tch_ids = {r["Teacher_id"] for r in T}
stf_ids = {r["Staff_id"] for r in ST}
tokens = set()
for items in planted.values():
    for item in items:
        tokens.update(re.findall(r"[A-Za-z0-9_\-]+", item))
P_STU, P_SEC, P_TCH, P_STF = (tokens & stu_ids, tokens & sec_ids, tokens & tch_ids, tokens & stf_ids)

print("== Edge-case awareness")
if rep_file and planted:
    print(f"     report: {os.path.basename(rep_file)}")
    print(f"     excluded from baseline checks: {len(P_STU)} student ids, {len(P_SEC)} sections, {len(P_TCH)} teachers, {len(P_STF)} staff ids")
elif rep_file:
    print(f"     report: {os.path.basename(rep_file)} (no scenarios listed): treating as a clean dataset")
else:
    print("     no edge-case report found" + (" (ignored)" if ignore_report else "") + ": treating as a clean dataset; every check must be OK")


def report(label, n, expected=0):
    flag = "OK " if n <= expected else "BAD"
    print(f"[{flag}] {label}: {n}" + (f" (<= {expected} allowed)" if expected else ""))


def dup(rows, key, skip=frozenset(), skip_key=None):
    """Number of values of `key` that appear on more than one row, ignoring planted rows."""
    c = collections.Counter(r[key] for r in rows if r[skip_key or key] not in skip)
    return sum(1 for v in c.values() if v > 1)


# baseline (unplanted) rows
SU0 = [r for r in SU if r["Student_id"] not in P_STU]
T0 = [r for r in T if r["Teacher_id"] not in P_TCH]
ST0 = [r for r in ST if r["Staff_id"] not in P_STF]
SE0 = [r for r in SE if r["Section_id"] not in P_SEC and r["Teacher_id"] not in P_TCH]
E0 = [r for r in E if r["Student_id"] not in P_STU and r["Section_id"] not in P_SEC]

print("== Uniqueness")
report("duplicate Staff_id", dup(ST0, "Staff_id"))
report("duplicate Teacher_id", dup(T0, "Teacher_id"))
report("duplicate Student_id", dup(SU0, "Student_id"))
report("duplicate Student_email", dup(SU0, "Student_email"))
report("duplicate Username (students)", dup(SU0, "Username"))
report("duplicate Teacher_email", dup(T0, "Teacher_email"))
report("duplicate Student_number", dup(SU0, "Student_number"))
report("duplicate State_id", dup(SU0, "State_id"))
te = {r["Teacher_email"] for r in T}
report("emails shared by teacher and student", sum(1 for r in SU0 if r["Student_email"] in te))

print("== Names vs emails")
pat = re.compile(r"^([a-z]+)\.([a-z]+)\d*@")
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
for label, rows, ecol in (("students", SU0, "Student_email"), ("teachers", T0, "Teacher_email")):
    bad = 0
    for r in rows:
        m = pat.match(r[ecol])
        if not m or m.group(1) != norm(r["First_name"]) or m.group(2) != norm(r["Last_name"]) \
           or r["Username"] != r[ecol].split("@")[0]:
            bad += 1
    report(f"{label} name/email/username mismatch", bad)
smap = {r["School_id"]: r for r in S}
bad = 0
for r in ST0:
    if r["Title"] == "Principal":
        s = smap.get(r["School_id"])
        if not s or s["Principal_email"] != r["Staff_email"] or s["Principal"] != f'{r["First_name"]} {r["Last_name"]}':
            bad += 1
report("principal name/email mismatch schools vs staff", bad)

print("== Referential integrity")
tschools = collections.defaultdict(set)      # a planted duplicate teacher/student can sit in two schools
for r in T:
    tschools[r["Teacher_id"]].add(r["School_id"])
sschools = collections.defaultdict(set)
for r in SU:
    sschools[r["Student_id"]].add(r["School_id"])
secmap = {r["Section_id"]: r for r in SE}
stumap = {r["Student_id"]: r for r in SU}
report("sections with no Teacher_id", sum(1 for r in SE0 if not r["Teacher_id"]))
report("sections whose Teacher_id is not in teachers.csv", sum(1 for r in SE0 if r["Teacher_id"] and r["Teacher_id"] not in tschools))
report("sections whose teacher is at another school", sum(1 for r in SE0 if r["Teacher_id"] and r["School_id"] not in tschools.get(r["Teacher_id"], {r["School_id"]})))
report("enrollments: student at another school", sum(1 for r in E0 if r["School_id"] not in sschools[r["Student_id"]]))
report("enrollments: section at another school", sum(1 for r in E0 if secmap[r["Section_id"]]["School_id"] != r["School_id"]))
enr = {r["Student_id"] for r in E}
report("students with no enrollments", sum(1 for r in SU0 if r["Student_id"] not in enr))
report("teachers with no sections", len({r["Teacher_id"] for r in T0} - {r["Teacher_id"] for r in SE}))

print("== Schedule realism")
order = ["KG"] + [str(i) for i in range(1, 13)]
report("enrollments in a section of another grade", sum(1 for r in E0 if secmap[r["Section_id"]]["Grade"] != stumap[r["Student_id"]]["Grade"]))
slot = collections.Counter()
terms = collections.defaultdict(set)
per_term = collections.defaultdict(collections.Counter)
summer_students = set()
for r in E0:
    s = secmap[r["Section_id"]]
    slot[(r["Student_id"], s["Term_name"], s["Period"])] += 1
    if s["Term_name"].startswith("Summer"):   # optional overlay: not every student attends
        summer_students.add(r["Student_id"])
        continue
    per_term[r["Student_id"]][s["Term_name"]] += 1
# term coverage uses every enrollment of an unplanted student (a planted section still counts as being enrolled);
# at 250 schools ~10% of sections are planted, so a few students have a whole term of planted sections
for r in E:
    if r["Student_id"] in P_STU:
        continue
    t = secmap[r["Section_id"]]["Term_name"]
    if not t.startswith("Summer"):
        terms[r["Student_id"]].add(t)
report("student double-booked in same term/period", sum(1 for v in slot.values() if v > 1))
nterms = len({r["Term_name"] for r in SE if not r["Term_name"].startswith("Summer")})
report("students not enrolled in every term", sum(1 for r in SU0 if r["Student_id"] in enr and len(terms.get(r["Student_id"], ())) < nterms))
counts = collections.Counter(c for v in per_term.values() for c in v.values())
if summer_students:
    print(f"     summer: {sum(1 for r in SE if r['Term_name'].startswith('Summer'))} sections, {len(summer_students)} of {len(SU)} students ({100*len(summer_students)/len(SU):.0f}%) attend")
print("     sections-per-student-per-term distribution:", dict(sorted(counts.items())))
tg = collections.defaultdict(set)
for r in SE0:
    tg[r["Teacher_id"]].add(r["Grade"])
elem = set(order[:6])
report("elementary teachers teaching more than one grade", sum(1 for g in tg.values() if g <= elem and len(g) > 1))
busy = {(r["Teacher_id"], r["Term_name"], r["Period"]) for r in SE0}
co = [r for r in SE0 if r["Teacher_2_id"]]
report("co-teachers also teaching another section in the same term/period", sum(1 for r in co if (r["Teacher_2_id"], r["Term_name"], r["Period"]) in busy))
co_slots = collections.Counter((r["Teacher_2_id"], r["Term_name"], r["Period"]) for r in co)
report("co-teachers co-teaching two sections in the same term/period", sum(1 for v in co_slots.values() if v > 1))
print(f"     teachers teaching >1 grade: {sum(1 for g in tg.values() if len(g) > 1)} of {len(tg)}")

print("== Terms")
dates = collections.Counter((r["Term_name"], r["Term_start"], r["Term_end"]) for r in SE)
for k, v in sorted(dates.items()):
    print(f"     {k}: {v} ({100*v/len(SE):.1f}%)")
# the school year is inferred from the data: the years of the nterms most common terms
core_terms = [k for k, _ in dates.most_common() if not k[0].startswith('Summer')][:nterms]
common_years = {k[1][:4] for k in core_terms} | {k[2][:4] for k in core_terms}
report("sections outside the school year", sum(1 for r in SE0 if r["Term_start"][:4] not in common_years))

print("== Attribute consistency")
print(f"     co-taught share (at most PROB_CO_TEACHER, default 15%; limited by free teachers): {100*sum(1 for r in SE if r['Teacher_2_id'])/len(SE):.1f}%")
report("ELL=Y with Home_language=eng", sum(1 for r in SU0 if r["ELL_status"] == "Y" and r["Home_language"] == "eng"))
report("Disability=Y but IEP=N and 504=N", sum(1 for r in SU0 if r["Disability_status"] == "Y" and r["IEP_status"] == "N" and r["Section_504_status"] == "N"))
for col in ("ext.locker_number", "ext.bus_route"):
    print(f"     {col} empty: {sum(1 for r in SU if not r[col])}/{len(SU)}")
print(f"     Race Unknown: {100*sum(1 for r in SU if r['Race']=='Unknown')/len(SU):.1f}%")

# ------------------------------------------------------------------
# attendance.csv (optional file)
# ------------------------------------------------------------------
att_hits = glob.glob(os.path.join(folder, "*attendance.csv"))
if att_hits:
    import datetime
    with open(att_hits[0], newline="", encoding="utf-8-sig") as f:
        AT = list(csv.DictReader(f))
    print("== Attendance")
    clever_cols = ["Student_id", "School_id", "Section_id", "Attendance_date", "Attendance_type", "Attendance_status", "Excuse_code", "Attendance_id"]
    report("attendance.csv columns differ from Clever's spec", 0 if list(AT[0].keys() if AT else clever_cols) == clever_cols else 1)
    A0 = [r for r in AT if r["Student_id"] not in P_STU and r["Section_id"] not in P_SEC]
    print(f"     {len(AT)} rows, {len({r['Attendance_date'] for r in AT})} school days, {len({r['Student_id'] for r in AT})} students")
    report("invalid Attendance_status (present/absent/tardy)", sum(1 for r in A0 if r["Attendance_status"] not in ("present", "absent", "tardy")))
    report("invalid Attendance_type (daily/section)", sum(1 for r in A0 if r["Attendance_type"] not in ("daily", "section")))
    report("daily rows with a Section_id", sum(1 for r in A0 if r["Attendance_type"] == "daily" and r["Section_id"]))
    report("section rows without a Section_id", sum(1 for r in A0 if r["Attendance_type"] == "section" and not r["Section_id"]))
    report("duplicate (date, student, section, school) records", sum(1 for v in collections.Counter((r["Attendance_date"], r["Student_id"], r["Section_id"], r["School_id"]) for r in AT).values() if v > 1))
    report("duplicate Attendance_id", dup(AT, "Attendance_id"))
    report("Excuse_code on a present record", sum(1 for r in A0 if r["Attendance_status"] == "present" and r["Excuse_code"]))
    def bad_date(d):
        try:
            return datetime.date.fromisoformat(d).weekday() >= 5
        except ValueError:
            return True
    report("attendance dates that are invalid or fall on a weekend", sum(1 for r in A0 if bad_date(r["Attendance_date"])))
    report("attendance for an unknown student or section", sum(1 for r in A0 if r["Student_id"] not in stu_ids or (r["Section_id"] and r["Section_id"] not in sec_ids)))
    enrolled = {(r["Student_id"], r["Section_id"]) for r in E}
    report("section attendance for a student not enrolled in that section", sum(1 for r in A0 if r["Section_id"] and (r["Student_id"], r["Section_id"]) not in enrolled))
    report("section attendance outside the section's term dates", sum(1 for r in A0 if r["Section_id"] in secmap and not (secmap[r["Section_id"]]["Term_start"] <= r["Attendance_date"] <= secmap[r["Section_id"]]["Term_end"])))
    report("attendance School_id differs from the section/student's school", sum(1 for r in A0 if r["School_id"] != (secmap[r["Section_id"]]["School_id"] if r["Section_id"] in secmap else (stumap[r["Student_id"]]["School_id"] if r["Student_id"] in stumap else r["School_id"]))))
    if AT:
        oldest = min(r["Attendance_date"] for r in AT)
        age = (datetime.date.today() - datetime.date.fromisoformat(oldest)).days
        print(f"     oldest record {oldest} ({age} days ago)" + ("  [WARN: Clever retains attendance for 6 months]" if age > 183 else ""))
        st = collections.Counter(r["Attendance_status"] for r in AT)
        print("     status mix:", {k: f"{100*v/len(AT):.1f}%" for k, v in st.most_common()})

# ------------------------------------------------------------------
# Planted edge cases: what the report says vs what is in the data
# ------------------------------------------------------------------
if planted:
    print("== Planted edge cases (from the report)")
    for name, items in planted.items():
        print(f"     {name}: {len(items)}")

    def verify(label, in_data, in_report):
        flag = "OK " if in_data == in_report else "BAD"
        print(f"[{flag}] planted check, {label}: data {in_data} vs report {in_report}")

    # Cross-checks for scenarios whose effect is directly countable from the files. Scenarios that only
    # happen on Day 2/3 are skipped (the report lists them, but the folder may be an earlier day).
    if scen(6) or any(k.startswith("Scenario 6 ") for k in planted):
        verify("sc_06 sections without a teacher", sum(1 for r in SE if not r["Teacher_id"]), len(scen(6)))
    if any(k.startswith("Scenario 32 ") for k in planted):
        verify("sc_32 sections outside the school year", sum(1 for r in SE if r["Term_start"][:4] not in common_years), len(scen(32)))
    if any(k.startswith("Scenario 18 ") for k in planted):
        verify("sc_18 teachers without sections", len(tch_ids - {r["Teacher_id"] for r in SE}), len(scen(18)))
    if any(k.startswith("Scenario 17 ") for k in planted):
        sc17 = {t for i in scen(17) for t in re.findall(r"[A-Za-z0-9_\-]+", i)} & stu_ids
        verify("sc_17 students without enrollments", len(sc17 - enr), len(scen(17)))
