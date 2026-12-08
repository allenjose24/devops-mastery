# DevOps Mastery — Repo Overview, Tracking Pipeline & Live Study Status

> Generated from a full read of `allenjose24/devops-mastery` (`main`, commit `57e53c0`, 2026-12-08 18:07 IST).
> Live status below is read directly from `.github/study-state.json` at that commit.

---

## 1. What this repo is

A public, ground-up record of building deep DevOps engineering expertise. The premise: most roadmaps teach commands, but this one also answers *why the command works*, by tagging every concept back to the OS, networking or CS fundamental underneath it.

**Tags used throughout:** `[OS]` Operating Systems · `[CN]` Networking · `[DBMS]` Databases · `[DS/ALGO]` Data Structures & Algorithms · `[SE]` Software Engineering · `[DM]` Discrete Math/Automata · `[SEC]` Security · `[PERF]` Performance

**The learning loop**

1. A **topic map** (markdown: mindmap tree + leveled table, *no explanations*) defines *what* to learn for a module.
2. The **`topic-map-teacher` Claude skill** (in `SKILL/`) researches each topic and teaches it section by section: concept, command, flag-by-flag breakdown, tie-backs, takeaways, `⚠ NOTE` pitfalls, comparison tables, and "Doubt Clarified" Q&A.
3. At the end of a module, the skill compiles everything into one colour-coded study document. Module 1's compiled notes are in the repo as a 43-page PDF.
4. A **GitHub Actions pipeline** schedules daily study sections, reminds you, and tracks what you finished (section 3 below).

### Roadmap

| Phase | Focus | Status (per root README) |
|---|---|---|
| 1 | Linux, OS Internals, Networking | 🟡 In progress |
| 2 | Git Internals, Advanced Networking | ⚪ Not started |
| 3 | Docker, Kubernetes | ⚪ Not started |
| 4 | AWS, Terraform, Ansible | ⚪ Not started |
| 5 | CI/CD, Observability | ⚪ Not started |

### Phase 1 content (8 topic-map files, 119 trackable sections)

| Module key | Topic map | Sections |
|---|---|---|
| `module-1` | Linux Foundations → Kernel Internals | 11 |
| `module-2` | Users & Permissions → Access Control Models | 15 |
| `module-3` | Processes → Scheduling → Concurrency | 16 |
| `module-4` | Memory Management → Virtual Memory → Advanced Tuning | 18 |
| `module-5` | Storage & Filesystems → Advanced Disk Management | 19 |
| `module-6a` | Networking Fundamentals → Protocols | 17 |
| `module-6b` | Linux Networking Internals, Security & Troubleshooting | 11 |
| `module-7` | Containers From First Principles | 12 |
| | **Total** | **119** |

Phase 1 capstone: build a minimal container runtime from scratch (`unshare` + `chroot` + cgroups) and write an incident-response runbook for a simulated "server under load".

### Repo layout

```
devops-mastery/
├── README.md                          # project pitch, roadmap, tags
├── LICENSE                            # MIT
├── Phase 1 — Linux, OS & Networking/
│   ├── README.md                      # module table + capstone + key connections
│   ├── Module1_..._Study_Notes.pdf    # compiled Module 1 notes (43 pages)
│   └── Modules/                       # the 8 topic-map .md files (pipeline reads these)
├── SKILL/
│   ├── topic-map-teacher.md           # teaching methodology + Word-doc formatting spec
│   └── topic-map-teacher.skill        # packaged skill bundle
├── scripts/
│   └── study_pipeline.py              # the whole tracking engine (~33 KB, stdlib only)
└── .github/
    ├── study-state.json               # the pipeline's persistent memory
    └── workflows/
        ├── morning-study.yml
        ├── evening-reminder.yml
        └── evening-sync.yml
```

---

## 2. How the pipeline sees your syllabus

The pipeline never keeps a hand-written syllabus. On every run, `parse_syllabus()` rebuilds it from the repo:

1. Scans top-level folders whose name starts with `Phase`.
2. Reads every `Modules/*.md` in natural sort order.
3. Takes each **top-level numbered branch of the Mindmap tree** (the `├── 1. Linux Landscape` lines inside the code fence) as one *section*. Trailing tags like `[OS: ...]` are stripped from the title.
4. If a file has no mindmap, it falls back to `## ` headings.
5. Gives each section a stable ID: `<phase-slug>:<module-slug>:<n>-<heading-slug>`.
6. Derives a short **module key** from the filename (`Module 2 — ...` → `module-2`, `Module 6A — ...` → `module-6a`).

So **adding a new `Modules/*.md` file is enough to extend the plan**; no config changes are needed.

---

## 3. How the tracking pipeline works

### 3.1 Schedule (all times IST)

| Time | Workflow | Cron (UTC) | Command | What it does |
|---|---|---|---|---|
| 11:00 AM | `morning-study.yml` | `30 5 * * *` | `study_pipeline.py morning` | Plans the day, builds the Google Tasks checklist, creates the calendar event |
| 9:00 PM | `evening-reminder.yml` | `30 15 * * *` | `study_pipeline.py evening_reminder` | Creates/updates a "log your progress" calendar event |
| 11:50 PM | `evening-sync.yml` | `20 18 * * *` | `study_pipeline.py evening_sync` | Reads Google Tasks, updates progress and streak, plans the *next* day |

All three also support `workflow_dispatch` (manual trigger), share one `concurrency` group (`devops-study-pipeline`, no cancel-in-progress) so they never overlap, and finish by committing **only** `.github/study-state.json` back to `main` (fetch → rebase → push).

### 3.2 Flow

```mermaid
flowchart TD
    A[Repo topic maps<br/>Modules/*.md] -->|parse_syllabus| B[119 sections]
    S[(study-state.json)] --> C
    B --> C[Remaining = all sections minus<br/>completed phases/modules/sections]
    C -->|Gemini 2.5 Flash picks<br/>or deterministic fallback| D[Today: up to 5 sections<br/>Next: up to 5 sections]
    D --> E[Google Tasks checklist<br/>module = parent task<br/>section = subtask]
    D --> F[Google Calendar event<br/>11:00 AM]
    E --> G[You tick sections off<br/>during the day]
    G --> H[11:50 PM sync reads ticked tasks]
    H --> I{Any new section ticked<br/>and Didn't study today<br/>NOT ticked?}
    I -->|yes| J[Mark sections done<br/>reset skip counter]
    I -->|no| K[Skip counter +1<br/>alert at 3+]
    J --> L[Roll up finished modules / phases]
    K --> L
    L --> S
    L -->|plan tomorrow| D
```

### 3.3 What each run does in detail

**Morning (11:00 AM)**
- Aligns `ongoing_phase` / `ongoing_module` to the first uncompleted section.
- Asks **Gemini 2.5 Flash** for a plan, given the first 16 remaining sections plus excerpts (up to 14 KB each) of at most two relevant module files. Gemini must return JSON: `today_section_ids`, `next_section_ids`, `morning_focus`, `evening_prompt`.
- IDs from Gemini are validated against the real candidate pool. If there's no API key, the call fails, or the output is empty, a **deterministic fallback** takes the next 4 sections for today and the 5 after them for "next".
- **Wipes** the Google Tasks list and rebuilds it: one parent task per module, one subtask per section (`[Today] …` / `[Next] …`, max 10 total), plus a top-level **"Didn't study today"** task. Each subtask's notes hold `section_id:<id>`.
- Creates or updates an 11:00 AM, 30-minute calendar event listing today's targets and the next-up preview.
- Saves `active_date_ist`, `today_section_ids`, `next_section_ids`, `morning_event_id` and the `subtask_to_section` map.

**Evening reminder (9:00 PM)**
- Creates or updates a 9:00 PM, 20-minute calendar event telling you to open Google Tasks and tick what you finished (or tick "Didn't study today").
- Adds the streak alert text if `consecutive_skips >= 3` or `streak_alert` is true.

**Evening sync (11:50 PM)**
- Fetches every task in the list, including completed and hidden ones.
- A section counts as done if its subtask is completed **and** its task ID is in `subtask_to_section`. Studying ahead (ticking a `[Next]` item) counts too.
- **Studied** → new IDs are added to `completed_in_ongoing_module`, the skip counter resets to 0, `streak_alert` clears.
- **Did not study** (nothing new ticked, *or* "Didn't study today" ticked) → `consecutive_skips += 1`; `streak_alert` turns on at 3.
- Appends a record to `history` (last 90 days kept) and writes `last_sync_summary`.
- **Rollover:** when every section of a module is done, the module key moves into `completed_modules` and its section IDs are removed from `completed_in_ongoing_module`; when every module in a phase is done, the phase moves into `completed_phases`.
- Immediately plans **tomorrow** (same Gemini/fallback logic) and rebuilds the task list, so tomorrow's checklist exists before midnight.

### 3.4 The state file

| Field | Meaning |
|---|---|
| `version` | State schema version (currently 2) |
| `completed_phases` / `completed_modules` | Coarse completion, stored as slugs/keys such as `module-1` |
| `ongoing_phase` / `ongoing_module` | Always recomputed as the first uncompleted section's phase/module |
| `completed_in_ongoing_module` | Section IDs finished in modules not yet fully complete |
| `consecutive_skips`, `streak_alert` | Streak tracking; alert at 3+ straight skipped days |
| `active_date_ist` | Date of the last morning/reminder run |
| `today_section_ids` / `next_section_ids` | Today's targets and the next-up preview |
| `morning_event_id` / `evening_event_id` | Calendar event IDs, reused to update instead of duplicate |
| `subtask_to_section` | Maps Google Tasks subtask IDs → section IDs (how ticks become progress) |
| `last_sync_summary` | Human-readable result of the last sync |
| `history` | Per-day log: date, outcome, newly completed IDs, skip count |

### 3.5 External services & secrets

Python 3.12, standard library only (`urllib`, no pip installs). Required repository secrets: `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`, `GOOGLE_CALENDAR_ID`, `GOOGLE_TASK_LIST_NAME` (defaults to "DevOps Study"). HTTP calls retry with exponential backoff on 429/5xx.

---

## 4. Live study status

**Source:** `.github/study-state.json` (version 2) at commit `57e53c0`, 2026-12-08 18:07 IST.

| Field | Value |
|---|---|
| Completed phases | none |
| Completed modules | `module-1` |
| Ongoing phase | `phase-1-linux-os-networking` |
| Ongoing module | `module-2` (Users & Permissions → Access Control Models) |
| Sections done in Module 2 | **0 of 15** |
| Consecutive skips | 0 |
| Streak alert | off |
| Today's plan / next-up | empty (no morning run since the reset) |
| History | empty |
| Last sync summary | none |

### Progress

```
Overall (Phase 1 topic maps):  11 / 119 sections   ≈ 9.2%
[██░░░░░░░░░░░░░░░░░░]

Modules complete:   1 of 8   (module-1)
Current module:     module-2   0 / 15 sections
Remaining:          108 sections
```

| Module | State |
|---|---|
| 1 — Linux Foundations | ✅ Complete (11/11) |
| 2 — Users & Permissions | 🟡 **Current**, 0/15 |
| 3 — Processes & Scheduling | ⚪ Not started (16) |
| 4 — Memory Management | ⚪ Not started (18) |
| 5 — Storage & Filesystems | ⚪ Not started (19) |
| 6A — Networking Fundamentals | ⚪ Not started (17) |
| 6B — Linux Networking Internals | ⚪ Not started (11) |
| 7 — Containers From First Principles | ⚪ Not started (12) |

### Next plan (if the morning run fired now)

Running the repo's own selection logic against the current state, the deterministic plan would be:

- **Today:** Module 2 §1 Identity Model, §2 User & Group Administration, §3 Password Storage & Authentication Stack, §4 The Permission Model (DAC basics)
- **Next up:** §5 Special Permission Bits, §6 Process Credentials, §7 Privilege Escalation (su & sudo), §8 ACLs & Extended Attributes, §9 Access Control Models (Theory)

Gemini may choose up to 5 for today instead of 4, but always in strict curriculum order.

### How the state got here

- **Dec 8, ~15:00–15:33 IST:** the pipeline was built (state file, script, three workflows) and the three bot commits (`morning plan`, `evening reminder`, `evening sync`) landed about two minutes apart, which looks like manual `workflow_dispatch` test runs rather than the real schedule. That sync logged **9 Module 1 sections** (§1–§9) as studied.
- **Dec 8, 18:06 IST:** the state file was rewritten to **version 2**. Module 1 was recorded as fully complete in `completed_modules` (including §10 Kernel Modules and §11 Capstone, which the v1 state still listed as planned), and the old `history` and today/next plans were cleared.
- Because of that reset, there is **no day-by-day history yet**; the streak counter starts at 0.

> **Caveat:** I could read the repo files and commit history, but not the GitHub Actions run logs, so I can't confirm whether the scheduled runs have fired successfully since the v2 reset.

---

## 5. Things worth knowing / possible issues

1. **Phase 1 will auto-complete before Modules 8–10 exist.** The Phase 1 README lists 10 modules (8 Shell Scripting, 9 Security Hardening, 10 Performance Engineering), but only 8 topic-map files exist. The pipeline only knows about files that exist, so finishing Module 7 will mark Phase 1 complete and the plan will show "None remaining". Add topic maps for 8–10 before then.
2. **README drift.** The root README says topic maps live in the Wiki, but the pipeline reads them from `Phase 1/Modules/`. The Phase 1 README links Module 1's PDF at `./module-01-linux-foundations-kernel-internals.pdf`, but the real file is `Module1_Linux_Foundations_Kernel_Internals_Study_Notes.pdf`. Module 1 also shows 🟡 there while the state file says complete. The README lists Module 6 as one module while the pipeline tracks `6a` and `6b` separately.
3. **"Didn't study today" wins.** If you tick it *and* finish sections, the day counts as a skip and the sections are not logged.
4. **Ticks are only recognised for the current checklist.** The list is wiped and rebuilt every morning (and every night after sync), so anything ticked after the 11:50 PM sync and before the next morning run is lost. Tick before 11:50 PM.
5. **Morning timing.** The cron fires at 11:00 AM IST, the same time as the calendar event it creates, and GitHub scheduled runs often start a few minutes late, so the "reminder" arrives at or after its own start time.
6. **Gemini planning is context-light:** `open_tasks` is always passed empty, so the AI never sees what's still unticked; the plan depends only on state and curriculum order.
7. **Streak alert wording:** at 3+ consecutive skips, the calendar titles and descriptions carry the "You are growing dumb..!" message.
