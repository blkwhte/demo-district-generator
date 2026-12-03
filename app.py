import streamlit as st
import os
import shutil
import datetime
from generator_core import current_school_start_year, DEFAULTS, EDGE_CASE_REGISTRY, STATIC_CASES, THREE_DAY_CASES, run_generation

st.set_page_config(page_title="Clever Demo Generator", page_icon="🏫")
st.title("🏫 Clever Demo District Generator")
st.markdown("Generate realistic, privacy-safe school datasets.")

# --- UI & CONFIGURATION ---
with st.sidebar:
    st.header("Configuration")
    config = DEFAULTS.copy()
    config["NUM_DISTRICTS"] = st.number_input("Number of Districts", min_value=1, value=DEFAULTS["NUM_DISTRICTS"])
    config["SCHOOLS_PER_DISTRICT"] = st.number_input("Schools per District", min_value=1, value=DEFAULTS["SCHOOLS_PER_DISTRICT"])
    config["ID_MODE"] = st.selectbox("ID Mode", ["alphanumeric", "sequential"], index=0)
    config["OUTPUT_SCHEMA"] = st.selectbox("Schema", ["standard", "anyschool", "both"], index=0)

    # --- OPTIONAL DATA FILES ---
    st.markdown("---")
    st.header("Optional Data Files")
    config["DO_ATTENDANCE"] = st.checkbox(
        "Generate Attendance Data",
        value=DEFAULTS.get("DO_ATTENDANCE", False),
        help="Generates attendance.csv in Clever's format for a short window of recent school days (weekdays inside a term). Clever keeps attendance for 6 months, so the default window is the most recent days up to today."
    )
    if config["DO_ATTENDANCE"]:
        config["ATT_DAYS"] = st.number_input("Attendance: school days", min_value=1, max_value=30, value=DEFAULTS.get("ATT_DAYS", 5))
        config["ATT_MODE"] = st.selectbox("Attendance mode", options=["Section", "Daily", "Both"], index=0, help="Section: one row per student per section per day. Daily: one row per student per day. Both: both row types. Output is capped at about 250,000 rows per district (students are sampled per school once the cap is hit).")
        config["ATT_START_DATE"] = st.text_input("Attendance start date (YYYY-MM-DD, optional)", value="", help="Leave blank for the most recent school days up to today. If set, attendance covers the next school days from this date.").strip()
    config["DO_RESOURCES"] = st.checkbox(
        "Generate Resources Data",
        value=DEFAULTS.get("DO_RESOURCES", False),
        help="Generates a resources.csv file for Clever content mapping. Each course in the district is assigned 1-3 synthetic resources (lessons, quizzes, assessments, etc.) with appropriate role assignments (teacher, student, or both). Resources are linked to courses via Course_number."
    )

col1, col2 = st.columns(2)
with col1:
    config["TEACHERS_PER_SCHOOL"] = st.text_input("Teachers per School (Range)", value=DEFAULTS["TEACHERS_PER_SCHOOL"])
    config["STUDENTS_PER_SECTION"] = st.text_input("Students per Section (Range)", value=DEFAULTS["STUDENTS_PER_SECTION"])
    config["SECTIONS_PER_TEACHER_TERM"] = st.number_input("Sections per Teacher (Term)", min_value=1, value=DEFAULTS["SECTIONS_PER_TEACHER_TERM"])

with col2:
    config["SCHOOL_START_YEAR"] = st.text_input("Start Year (YYYY)", value=str(current_school_start_year()), help="Defaults to the current school year, based on today's date.")
    config["NUM_TERMS"] = st.selectbox("Terms per Year", [2, 3, 4], index=0)
    config["INCLUDE_SUMMER"] = st.checkbox("Include Summer Session?", value=DEFAULTS["INCLUDE_SUMMER"], help="Adds a small summer term: about 35% of teachers teach 1-2 summer sections (math, reading, credit recovery) that only some students attend.")

with st.expander("Demographics Probabilities"):
    config["PROB_FRL"] = st.slider("Free/Reduced Lunch", 0.0, 1.0, DEFAULTS["PROB_FRL"])
    config["PROB_IEP"] = st.slider("IEP", 0.0, 1.0, DEFAULTS["PROB_IEP"])
    config["PROB_HISPANIC"] = st.slider(
        "Hispanic/Latino",
        0.0, 1.0, DEFAULTS["PROB_HISPANIC"],
        help="Sets the share of students identified as Hispanic/Latino. This also drives two correlated fields: students with higher Hispanic/Latino prevalence will have proportionally more Spanish home-language speakers, and ELL status is derived from the combination of both — so raising this slider increases Spanish speakers and ELL students across the district."
    )
    config["PROB_504"] = st.slider("504 Plan", 0.0, 1.0, DEFAULTS["PROB_504"])
    config["PROB_GIFTED"] = st.slider("Gifted", 0.0, 1.0, DEFAULTS["PROB_GIFTED"])

with st.expander("Advanced Settings"):
    config["EMAIL_DOMAIN"] = st.text_input("Custom Email Domain", value=DEFAULTS["EMAIL_DOMAIN"])
    config["USERNAME_FMT"] = st.selectbox("Username Format", ["first.last", "f.last", "f_last", "flast"], index=0)
    config["DO_CONTACTS"] = st.checkbox("Contacts", value=DEFAULTS["DO_CONTACTS"])
    config["DO_EXTENSIONS"] = st.checkbox("Extensions", value=DEFAULTS["DO_EXTENSIONS"])
    config["PROB_CO_TEACHER"] = st.slider(
        "Co-Teacher Probability",
        0.0, 1.0, DEFAULTS["PROB_CO_TEACHER"],
        help="Probability that any given section is assigned a co-teacher (Teacher_2_id). At 15% roughly 1 in 7 sections will have a co-teacher, which reflects realistic district patterns for inclusion and IEP classrooms. Set to 0 to disable entirely."
    )

# --- EDGE CASES ---
selected_edge_cases = []

def _set_all(child_keys, master_key):
    """'Select All' callback: set every child checkbox to the master's state. (A checkbox with a key keeps
    its own state, so changing its `value=` argument no longer re-checks it.)"""
    for k in child_keys:
        st.session_state[k] = st.session_state[master_key]

with st.expander("📋 Edge Cases — Static Scenarios (Single-Day)", expanded=False):
    st.checkbox("Select All Static", key="select_all_static", on_change=_set_all,
                args=([ec["key"] for ec in STATIC_CASES], "select_all_static"))
    st.markdown("---")
    for ec in STATIC_CASES:
        checked = st.checkbox(
            f"**Sc {ec['number']}** — {ec['label']}",
            help=ec["description"],
            key=ec["key"]
        )
        if checked:
            selected_edge_cases.append(ec["key"])

with st.expander("🔄 Edge Cases — 3-Day Rotation Scenarios", expanded=False):
    st.info("Enabling any of these will automatically generate Day 1, Day 2, and Day 3 output folders.", icon="ℹ️")
    st.checkbox("Select All 3-Day", key="select_all_3day", on_change=_set_all,
                args=([ec["key"] for ec in THREE_DAY_CASES], "select_all_3day"))
    st.markdown("---")
    for ec in THREE_DAY_CASES:
        checked = st.checkbox(
            f"**Sc {ec['number']}** — {ec['label']}",
            help=ec["description"],
            key=ec["key"]
        )
        if checked:
            selected_edge_cases.append(ec["key"])

config["EDGE_CASES"] = selected_edge_cases

if selected_edge_cases:
    needs_3day = any(ec["key"] in selected_edge_cases for ec in THREE_DAY_CASES)
    st.success(f"{len(selected_edge_cases)} edge case scenario(s) selected" + (" · 3-day output enabled" if needs_3day else ""))

# --- EXECUTION ---
base_output_dir = 'district_data_output'
zip_path = f"{base_output_dir}.zip"

if st.button("Generate Data", type="primary"):
    # Only the finished zip is kept on disk; clear out any previous run first.
    if os.path.exists(base_output_dir): shutil.rmtree(base_output_dir)
    if os.path.exists(zip_path): os.remove(zip_path)
    st.session_state.pop("zip_ready", None)

    progress_bar = st.progress(0)
    status_text = st.empty()

    def update_status(msg): status_text.text(msg)
    def update_progress(val): progress_bar.progress(val)

    run_generation(config, base_output_dir, status_callback=update_status, progress_callback=update_progress)

    status_text.text("Generation complete. Creating archive...")
    shutil.make_archive(base_output_dir, 'zip', base_output_dir)
    shutil.rmtree(base_output_dir)   # the zip is all that is served; don't keep a second copy on disk
    st.session_state["zip_ready"] = True
    status_text.success("Generation complete.")

# The button lives outside the Generate block and the zip is remembered in session_state, so the page
# keeps the download after a rerun (Streamlit reruns the script on every widget interaction).
if st.session_state.get("zip_ready") and os.path.exists(zip_path):
    st.caption(f"Archive ready: {os.path.getsize(zip_path) / 1e6:,.0f} MB")
    with open(zip_path, "rb") as fp:
        st.download_button(label="Download Data (ZIP)", data=fp, file_name="district_data_output.zip",
                           mime="application/zip", on_click="ignore")

# Environment details, handy when something behaves differently on a hosted deployment.
with st.expander("Diagnostics", expanded=False):
    import sys, resource, importlib.metadata as md
    def _ver(pkg):
        try: return md.version(pkg)
        except Exception: return "not installed"
    _peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    _peak_mb = _peak / 1024 if sys.platform != "darwin" else _peak / (1024 * 1024)
    st.code(
        f"python     {sys.version.split()[0]}\n"
        f"streamlit  {_ver('streamlit')}\n"
        f"starlette  {_ver('starlette')}\n"
        f"tornado    {_ver('tornado')}\n"
        f"peak memory of this app process so far: {_peak_mb:,.0f} MB",
        language="text")
