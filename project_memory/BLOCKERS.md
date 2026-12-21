> **Historical snapshot (round 5), kept unchanged below.** Superseded at closure (2026-12-21); the current state is
> `research/FINAL_PROJECT_CLOSURE_REPORT.md` and `project_memory/PROJECT_STATE.md`.

# Blockers — 2026-12-18 (round 5)

| Blocker | Owner | What unblocks it |
|---|---|---|
| Live demo URL | Author | Unchanged from round 3 (below) |
| AI-use disclosure wording | Author | Rewrite in your own words |
| No validated external S/V benchmark for the round-5 model | Research | A new beat-level set that passes the detector-validity gate (MGH/MF failed) |
| AF false S (24.7 % on SHDB-AF; 25–37 % on 5 datasets) | Research | An S-preserving AF mechanism; AF3/AF3b reweighting breaks svdb S recall |

---

# Blockers — 2026-12-18 (round 4)

| Blocker | Owner | What unblocks it |
|---|---|---|
| Live demo URL | Author | Unchanged from round 3 (below) |
| AI-use disclosure wording | Author | Rewrite in your own words |
| S detection outside MIT-BIH-like data (L4 47.9 %); AF false S (30–37 % on 4 datasets) | Research | New reserved benchmark + new hypothesis (AF2 with S-preserving constraint). No locked data left |

---

# Blockers — 2026-12-17 (round 3)

| Blocker | Owner | What unblocks it |
|---|---|---|
| Live demo URL | Author | Sign in at share.streamlit.io with GitHub → Create app → repo `arnav-156/RhythmCheck-ECG-heartbeat-triage`, branch `main`, file `app.py` → Deploy. Put the URL in README line 6, then ask for the deployed-app test (fresh browser, mobile, inference, cold start) |
| AI-use disclosure wording | Author | Review and rewrite the README section in your own words |
| Sustained S / AF false S / ltafdb V recall | Research | All benchmarks are consumed. A next round needs a new untouched benchmark plus atrial-activity analysis tested on beat-labelled AF data |
| 3-day commit history (brief) | Author | Cannot be created honestly after the fact |

---

# Blockers

| Blocker | Owner | What unblocks it |
|---|---|---|
| Live demo URL | Author | Sign in at share.streamlit.io with GitHub → Create app → repo `arnav-156/RhythmCheck-ECG-heartbeat-triage`, branch `main`, file `app.py` → Deploy; then put the URL in README line 6 |
| AI-use disclosure wording | Author | Review and edit the README section in your own words |
| DS2 S recall (record 232) | Research | Needs P-wave / rhythm-onset modelling and a *new* reserved benchmark; DS2 and INCART are used up for development decisions |
| 3-day commit history (brief) | Author | Cannot be created honestly after the fact; work happened on one day |
