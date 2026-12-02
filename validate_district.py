#!/usr/bin/env python3
"""Validate a Clever Demo District Generator output folder.

Usage: python validate_district.py <folder_with_csvs>
Expects schools, staff, teachers, sections, students, enrollments CSVs
(file names may have any prefix, e.g. "students.csv" or "abc-students.csv").
Prints counts for every check; edge-case rows are expected to show small
nonzero numbers, baseline problems should be zero.
"""
import csv, collections, glob, os, re, sys

folder = sys.argv[1]
def load(kind):
    hits = glob.glob(os.path.join(folder, f"*{kind}.csv"))
    if not hits: sys.exit(f"missing {kind}.csv in {folder}")
    with open(hits[0], newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

S, ST, T, SE, SU, E = (load(k) for k in
    ("schools", "staff", "teachers", "sections", "students", "enrollments"))

def dup(rows, key):
    c = collections.Counter(r[key] for r in rows)
    return sum(1 for v in c.values() if v > 1)

def report(label, n, expected_edge=0):
    flag = "OK " if n <= expected_edge else "BAD"
    print(f"[{flag}] {label}: {n}" + (f" (<= {expected_edge} planted edge cases allowed)" if expected_edge else ""))

print("== Uniqueness (planted multi-school edge cases allow 1 each)")
report("duplicate Staff_id", dup(ST, "Staff_id"), 1)
report("duplicate Teacher_id", dup(T, "Teacher_id"), 1)
report("duplicate Student_id", dup(SU, "Student_id"), 1)
report("duplicate Student_email", dup(SU, "Student_email"), 1)
report("duplicate Username (students)", dup(SU, "Username"), 1)
report("duplicate Teacher_email", dup(T, "Teacher_email"), 1)
report("duplicate Student_number", dup(SU, "Student_number"), 1)
report("duplicate State_id", dup(SU, "State_id"), 1)
te = {r["Teacher_email"] for r in T}
report("emails shared by teacher and student", sum(1 for r in SU if r["Student_email"] in te))

print("== Names vs emails")
pat = re.compile(r"^([a-z]+)\.([a-z]+)\d*@")
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
for label, rows, ecol in (("students", SU, "Student_email"), ("teachers", T, "Teacher_email")):
    bad = 0
    for r in rows:
        m = pat.match(r[ecol])
        if not m or m.group(1) != norm(r["First_name"]) or m.group(2) != norm(r["Last_name"]) \
           or r["Username"] != r[ecol].split("@")[0]:
            bad += 1
    report(f"{label} name/email/username mismatch", bad)
smap = {r["School_id"]: r for r in S}
bad = 0
for r in ST:
    if r["Title"] == "Principal":
        s = smap.get(r["School_id"])
        if not s or s["Principal_email"] != r["Staff_email"] or s["Principal"] != f'{r["First_name"]} {r["Last_name"]}':
            bad += 1
report("principal name/email mismatch schools vs staff", bad, 1)

print("== Referential integrity")
tmap = {r["Teacher_id"]: r for r in T}
secmap = {r["Section_id"]: r for r in SE}
stumap = {r["Student_id"]: r for r in SU}
report("sections whose teacher is at another school", sum(1 for r in SE if tmap[r["Teacher_id"]]["School_id"] != r["School_id"]), 11)
report("enrollments: student at another school", sum(1 for r in E if stumap[r["Student_id"]]["School_id"] != r["School_id"]), 1)
enr = {r["Student_id"] for r in E}
report("students with no enrollments", sum(1 for r in SU if r["Student_id"] not in enr), 1)
report("teachers with no sections", len(set(tmap) - {r["Teacher_id"] for r in SE}), 1)

print("== Schedule realism")
order = ["KG"] + [str(i) for i in range(1, 13)]
report("enrollments in a section of another grade", sum(1 for r in E if secmap[r["Section_id"]]["Grade"] != stumap[r["Student_id"]]["Grade"]), 50)
slot = collections.Counter()
terms = collections.defaultdict(set)
per_term = collections.defaultdict(collections.Counter)
summer_students = set()
for r in E:
    s = secmap[r["Section_id"]]
    slot[(r["Student_id"], s["Term_name"], s["Period"])] += 1
    if s["Term_name"].startswith("Summer"):   # optional overlay: not every student attends
        summer_students.add(r["Student_id"])
        continue
    terms[r["Student_id"]].add(s["Term_name"])
    per_term[r["Student_id"]][s["Term_name"]] += 1
report("student double-booked in same term/period", sum(1 for v in slot.values() if v > 1))
nterms = len({r["Term_name"] for r in SE if not r["Term_name"].startswith("Summer")})
report("students not enrolled in every term", sum(1 for v in terms.values() if len(v) < nterms), 1)
counts = collections.Counter(c for v in per_term.values() for c in v.values())
if summer_students:
    print(f"     summer: {sum(1 for r in SE if r['Term_name'].startswith('Summer'))} sections, {len(summer_students)} of {len(SU)} students ({100*len(summer_students)/len(SU):.0f}%) attend")
print("     sections-per-student-per-term distribution:", dict(sorted(counts.items())))
tg = collections.defaultdict(set)
for r in SE:
    tg[r["Teacher_id"]].add(r["Grade"])
elem = [t for t, g in tg.items() if g <= set(order[:6])]
busy = {(r["Teacher_id"], r["Term_name"], r["Period"]) for r in SE}
co = [r for r in SE if r["Teacher_2_id"]]
report("co-teachers also teaching another section in the same term/period", sum(1 for r in co if (r["Teacher_2_id"], r["Term_name"], r["Period"]) in busy))
co_slots = collections.Counter((r["Teacher_2_id"], r["Term_name"], r["Period"]) for r in co)
report("co-teachers co-teaching two sections in the same term/period", sum(1 for v in co_slots.values() if v > 1))
print(f"     teachers teaching >1 grade: {sum(1 for g in tg.values() if len(g) > 1)} of {len(tg)}")

print("== Terms")
from collections import Counter
dates = Counter((r["Term_name"], r["Term_start"], r["Term_end"]) for r in SE)
for k, v in sorted(dates.items()):
    print(f"     {k}: {v} ({100*v/len(SE):.1f}%)")
# the school year is inferred from the data: the years of the nterms most common terms
core_terms = [k for k, _ in dates.most_common() if not k[0].startswith('Summer')][:nterms]
common_years = {k[1][:4] for k in core_terms} | {k[2][:4] for k in core_terms}
bad_terms = sum(1 for r in SE if r["Term_start"][:4] not in common_years)
report("sections outside the school year (sc_32 should be rare)", bad_terms, max(1, len(SE)//50))

print("== Attribute consistency")
print(f"     co-taught share (at most PROB_CO_TEACHER, default 15%; limited by free teachers): {100*sum(1 for r in SE if r['Teacher_2_id'])/len(SE):.1f}%")
report("ELL=Y with Home_language=eng", sum(1 for r in SU if r["ELL_status"] == "Y" and r["Home_language"] == "eng"))
report("Disability=Y but IEP=N and 504=N", sum(1 for r in SU if r["Disability_status"] == "Y" and r["IEP_status"] == "N" and r["Section_504_status"] == "N"))
for col in ("ext.locker_number", "ext.bus_route"):
    print(f"     {col} empty: {sum(1 for r in SU if not r[col])}/{len(SU)}")
print(f"     Race Unknown: {100*sum(1 for r in SU if r['Race']=='Unknown')/len(SU):.1f}%")
