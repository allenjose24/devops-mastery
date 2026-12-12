# DevOps Mastery

A public, ground-up record of building deep DevOps engineering expertise —
not just "learn the tool," but understanding the Operating Systems, Networking,
and Computer Science fundamentals every DevOps tool is actually built on.

## Why this repo exists

Most DevOps roadmaps teach commands. This one insists on also answering
*why the command works* — tagging every concept back to the underlying
fundamental (OS, Networking, DBMS, Algorithms, Security, Performance)
wherever a genuine connection exists.

## How this repo is organized

- **This repo** contains the finished study material — one PDF per module,
  organized by phase, containing the full taught content, mindmaps, tables,
  and notes.
- **The [Wiki](../../wiki)** contains the topic-map for every module — the
  structured curriculum (what to learn) before it was taught and compiled
  into the PDFs here.

## Roadmap

| Phase | Focus |
|---|---|
| 1 | Linux, OS Internals, Networking |
| 2 | Git Internals, Advanced Networking |
| 3 | Docker, Kubernetes |
| 4 | AWS, Terraform, Ansible |
| 5 | CI/CD, Observability |

## Live Study Progress

Everything between the markers below is regenerated automatically from
[`.github/study-state.json`](.github/study-state.json) by
[`scripts/render_status.py`](scripts/render_status.py) after every pipeline run
(11:00 AM, 9:00 PM and 11:50 PM IST). Do not edit it by hand.

<!-- STATUS:START -->
_Auto-generated from `.github/study-state.json` by `scripts/render_status.py`. Do not edit by hand._

| Field | Value |
|---|---|
| Completed phases | none |
| Completed modules | `module-1` |
| Ongoing phase | `phase-1-linux-os-networking` |
| Ongoing module | `module-2` |
| Consecutive skips | 4 |
| Streak alert | 🚨 ON |
| Last planned day (IST) | 2026-12-12 |
| Last sync | Did not study on 2026-12-12 (4 straight days). You are growing dumb..! |

### Progress

```
Overall:  11 / 119 sections  ≈ 9.2%
[██░░░░░░░░░░░░░░░░░░]

Modules complete: 1 of 8
Remaining sections: 108
```

#### Phase 1 — Linux, OS & Networking

| Module | Progress | State |
|---|---|---|
| Module 1 — Linux Foundations → Kernel Internals | 11/11 `██████████` | ✅ Complete |
| Module 2 — Users & Permissions → Access Control Models | 0/15 `░░░░░░░░░░` | 🟡 **Current** |
| Module 3 — Processes → Scheduling → Concurrency | 0/16 `░░░░░░░░░░` | ⚪ Not started |
| Module 4 — Memory Management → Virtual Memory → Advanced Tuning | 0/18 `░░░░░░░░░░` | ⚪ Not started |
| Module 5 — Storage & Filesystems → Advanced Disk Management | 0/19 `░░░░░░░░░░` | ⚪ Not started |
| Module 6A — Networking Fundamentals → Protocols | 0/17 `░░░░░░░░░░` | ⚪ Not started |
| Module 6B — Linux Networking Internals, Security & Troubleshooting | 0/11 `░░░░░░░░░░` | ⚪ Not started |
| Module 7 — Containers From First Principles | 0/12 `░░░░░░░░░░` | ⚪ Not started |

### Today's plan & next up

**Today**

- [ ] Module 2 — Users & Permissions → Access Control Models → 1. Identity Model: Users & Groups [OS: process/file ownership]
- [ ] Module 2 — Users & Permissions → Access Control Models → 2. User & Group Administration
- [ ] Module 2 — Users & Permissions → Access Control Models → 3. Password Storage & Authentication Stack [SEC][DS/ALGO]
- [ ] Module 2 — Users & Permissions → Access Control Models → 4. The Permission Model (DAC basics) [OS: file access control]

**Next up**

- [ ] Module 2 — Users & Permissions → Access Control Models → 5. Special Permission Bits [OS][SEC]
- [ ] Module 2 — Users & Permissions → Access Control Models → 6. Process Credentials [OS: process identity]
- [ ] Module 2 — Users & Permissions → Access Control Models → 7. Privilege Escalation Tools: su & sudo
- [ ] Module 2 — Users & Permissions → Access Control Models → 8. Beyond rwx: ACLs & Extended Attributes [OS][SEC]
- [ ] Module 2 — Users & Permissions → Access Control Models → 9. Access Control Models (Theory) [SEC][DM]

### Recent history (last 7 synced days)

| Date (IST) | Outcome | Sections logged | Skip streak |
|---|---|---|---|
| 2026-12-12 | ❌ did not study | 0 | 4 |
| 2026-12-11 | ❌ did not study | 0 | 3 |
| 2026-12-10 | ❌ did not study | 0 | 2 |
| 2026-12-09 | ❌ did not study | 0 | 1 |

<!-- STATUS:END -->

## How the tracking pipeline works

Three GitHub Actions workflows run `scripts/study_pipeline.py` every day (all times IST):

| Time | Workflow | What it does |
|---|---|---|
| 11:00 AM | `morning-study` | Plans today's sections, builds the Google Tasks checklist, creates the calendar event |
| 9:00 PM | `evening-reminder` | Calendar reminder to tick off what you finished |
| 11:50 PM | `evening-sync` | Reads ticked tasks, updates progress and streak, plans tomorrow |

After each run, `scripts/render_status.py` rewrites the live progress block above and the workflow commits it together with `study-state.json`.

```mermaid
flowchart TD
    A["Topic maps<br/>Modules/*.md"] -->|parse_syllabus| B["All sections"]
    S[("study-state.json")] --> C["Remaining sections<br/>all minus completed"]
    B --> C
    C -->|"Gemini 2.5 Flash picks<br/>or deterministic fallback"| D["Today: up to 5 sections<br/>Next: up to 5 sections"]
    D --> E["Google Tasks checklist<br/>module = parent, section = subtask"]
    D --> F["Google Calendar event<br/>11:00 AM"]
    E --> G["You tick sections off<br/>during the day"]
    G --> H["11:50 PM sync reads ticked tasks"]
    H --> I{"New section ticked and<br/>Didn't study today NOT ticked?"}
    I -->|yes| J["Mark sections done<br/>reset skip counter"]
    I -->|no| K["Skip counter +1<br/>alert at 3 or more"]
    J --> L["Roll up finished<br/>modules and phases"]
    K --> L
    L --> S
    L -->|plan tomorrow| D
    S --> R["render_status.py<br/>rewrites live block in README.md"]
    R --> M["Commit study-state.json<br/>and README.md to main"]
```


## Tags used throughout
`[OS]` Operating Systems · `[CN]` Networking · `[DBMS]` Databases ·
`[DS/ALGO]` Data Structures & Algorithms · `[SE]` Software Engineering ·
`[DM]` Discrete Math/Automata · `[SEC]` Security · `[PERF]` Performance

## License
MIT — reuse, fork, or adapt this structure for your own learning.
