# Configuration Reference

All settings are available in both the web app (sidebar + expanders) and the CLI (interactive prompts). Defaults can also be permanently changed by editing the `DEFAULTS` dictionary in `generator_core.py`.

---

## District Structure

| Setting | Default | Description |
|---|---|---|
| `NUM_DISTRICTS` | `1` | Number of districts to generate. Each district gets its own output folder. |
| `SCHOOLS_PER_DISTRICT` | `5` | Number of schools per district. School types are distributed automatically — see [Data Realism](data-realism.md). |
| `TEACHERS_PER_SCHOOL` | `"15-30"` | Range string. A random value within the range is picked per school, creating organic variance. |
| `STUDENTS_PER_SECTION` | `"18-32"` | Range string. Target class size for core subjects (elementary a little smaller, PE/Art a little larger); actual sections are clamped to roughly 15-35. Also sizes the student body: about teachers x average size x 0.9 students per school. |
| `SECTIONS_PER_TEACHER_TERM` | `5` | Number of class periods per term. Every student gets exactly one grade-matched section per period in every term (no double-booking); a teacher teaches at most one section per period. |

## Academic Calendar

| Setting | Default | Description |
|---|---|---|
| `SCHOOL_START_YEAR` | `"2025"` | The fall start year. A 2025 value generates terms spanning 2025–2026. |
| `NUM_TERMS` | `2` | Number of academic terms per year: 2 = semesters (`Sem 1`/`Sem 2`), 3 = trimesters (`Tri 1`-`Tri 3`), 4 = quarters (`Q1`-`Q4`). Every student is enrolled in every term. |
| `INCLUDE_SUMMER` | `True` | Adds a `Summer <year+1>` term (Jun 1-Jul 30) on top of the core terms. About 35% of teachers each teach 1-2 small summer sections (Summer Math, Summer Reading, plus Summer Credit Recovery in grades 9-12), grade-matched and with 6-14 students each. Only students who sign up attend (roughly 15-20% of a school), so summer is the one term students are not expected to be enrolled in. |

## Output

| Setting | Default | Description |
|---|---|---|
| `ID_MODE` | `"alphanumeric"` | `"alphanumeric"` generates prefixed hex IDs (e.g. `stu-a3f9b2`). `"sequential"` generates numeric IDs. |
| `OUTPUT_SCHEMA` | `"standard"` | `"standard"` for Clever CSV schema, `"anyschool"` for AnySchool schema, `"both"` for both. |
| `EMAIL_DOMAIN` | `""` | Custom email domain. Leave blank to auto-generate `{districtname}.k12.edu`. |
| `USERNAME_FMT` | `"first.last"` | Username format. Options: `first.last`, `f.last`, `f_last`, `flast`. |

## Demographics

These control the probability that any given student has each attribute. All values are floats between 0.0 and 1.0.

| Setting | Default | Notes |
|---|---|---|
| `PROB_FRL` | `0.45` | Free/Reduced Lunch eligibility. |
| `PROB_IEP` | `0.12` | Individualized Education Program. Students with an IEP always have `Disability_status = Y`. |
| `PROB_HISPANIC` | `0.19` | Hispanic/Latino identity. **This is a cascade slider** — raising it also increases Spanish home language speakers and ELL students proportionally. See [Data Realism](data-realism.md) for details. |
| `PROB_504` | `0.05` | Section 504 Plan. Students with a 504 plan always have `Disability_status = Y`. |
| `PROB_GIFTED` | `0.08` | Gifted/talented designation. |
| ~~`PROB_DISABILITY`~~ | removed | `Disability_status` is now derived: `Y` exactly when a student has an IEP or a 504 plan. Disability type is drawn from the 13 IDEA categories with national-style weights (SLD, speech/language, other health impairment, autism, ...); 504-only students skew toward other health impairment. |

> **Note:** `ELL_status` and `Home_language` are not standalone sliders — they are derived from `PROB_HISPANIC` using a correlation matrix. See [Data Realism](data-realism.md).

## Optional Features

| Setting | Default | Description |
|---|---|---|
| `DO_CONTACTS` | `True` | Whether to include household contact rows for each student (parent/guardian name, phone, email, relationship). |
| `DO_EXTENSIONS` | `False` | When `True`, fills `ext.locker_number` (grades 6-12 only) and `ext.bus_route` (~60% of students, `Route 1`-`Route 45`). When `False` both columns are intentionally empty. |
| `DO_ATTENDANCE` | `False` | When `True`, writes `attendance.csv` in Clever's format (see [Output Schema](output-schema.md)). No file is created when `False`. |
| `DO_RESOURCES` | `False` | When `True`, writes `resources.csv`: 1-3 synthetic resources per course, capped at 25 rows per district and sampled across all schools. |
| `ATT_START_DATE` | `""` (auto) | First day of the attendance window (`YYYY-MM-DD`). Empty = the most recent `ATT_DAYS` school days up to today (or the end of the last term if the year is over; before the first day of school, the first `ATT_DAYS` school days). If set, attendance covers the next `ATT_DAYS` school days from that date. School days are Mon-Fri inside a term. Clever keeps attendance for 6 months after `attendance_date`, so keep the window recent. |
| `ATT_DAYS` | `5` | Number of school days of attendance to generate. Small by default on purpose. |
| `ATT_MODE` | `"Section"` | `"Section"` = one row per student per section per day; `"Daily"` = one row per student per day; `"Both"` = both. Output is capped at 250,000 rows per district (`MAX_ATTENDANCE_ROWS`), split evenly across schools; once a school hits its share, remaining students get no attendance. |

## Edge Cases

`EDGE_CASES` is a list of scenario keys (e.g. `["sc_01", "sc_07"]`). An empty list generates a clean dataset with no edge cases. See [Edge Cases](edge-cases.md) for the full scenario catalog.
