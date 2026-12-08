#!/usr/bin/env python3
"""Render the live study status from .github/study-state.json into markdown files.

Rewrites everything between <!-- STATUS:START --> and <!-- STATUS:END --> in each
target file. Output depends only on the state file and the topic maps (no
timestamps), so unchanged progress produces no git diff.

Usage: python3 scripts/render_status.py [target.md ...]
Default target: README.md
"""
from __future__ import annotations

import re
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study_pipeline as sp  # noqa: E402

START, END = "<!-- STATUS:START -->", "<!-- STATUS:END -->"
DEFAULT_TARGETS = ["README.md"]


def bar(done: int, total: int, width: int = 20) -> str:
    filled = round(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


def short_module(name: str) -> str:
    return re.sub(r"\s*\(.*\)\s*$", "", name)


def render() -> str:
    sections = sp.parse_syllabus(sp.REPO_ROOT)
    state = sp.load_state()
    by_id = {s["id"]: s for s in sections}
    in_progress_ids = set(state.get("completed_in_ongoing_module", []))
    done_modules = set(state.get("completed_modules", []))
    done_phases = set(state.get("completed_phases", []))

    # group sections by (phase, module), keeping curriculum order
    mods: OrderedDict[tuple[str, str], list[dict]] = OrderedDict()
    for s in sections:
        mods.setdefault((s["phase"], s["module_key"]), []).append(s)

    def sec_done(s: dict) -> bool:
        return (
            sp.is_phase_completed(s, done_phases)
            or sp.is_module_completed(s, done_modules)
            or s["id"] in in_progress_ids
        )

    total = len(sections)
    done_total = sum(1 for s in sections if sec_done(s))
    modules_total = len(mods)
    modules_done = sum(1 for v in mods.values() if all(sec_done(s) for s in v))
    ongoing_mod = state.get("ongoing_module")

    out: list[str] = []
    out.append("_Auto-generated from `.github/study-state.json` by `scripts/render_status.py`. Do not edit by hand._\n")

    out.append("| Field | Value |")
    out.append("|---|---|")
    out.append(f"| Completed phases | {', '.join(f'`{p}`' for p in state.get('completed_phases', [])) or 'none'} |")
    out.append(f"| Completed modules | {', '.join(f'`{m}`' for m in state.get('completed_modules', [])) or 'none'} |")
    out.append(f"| Ongoing phase | `{state.get('ongoing_phase') or '-'}` |")
    out.append(f"| Ongoing module | `{ongoing_mod or '-'}` |")
    out.append(f"| Consecutive skips | {state.get('consecutive_skips', 0)} |")
    out.append(f"| Streak alert | {'🚨 ON' if state.get('streak_alert') else 'off'} |")
    out.append(f"| Last planned day (IST) | {state.get('active_date_ist') or 'none yet'} |")
    out.append(f"| Last sync | {state.get('last_sync_summary') or 'none yet'} |")
    out.append("")

    out.append("### Progress\n")
    pct = (100 * done_total / total) if total else 0
    out.append("```")
    out.append(f"Overall:  {done_total} / {total} sections  ≈ {pct:.1f}%")
    out.append(f"[{bar(done_total, total)}]")
    out.append("")
    out.append(f"Modules complete: {modules_done} of {modules_total}")
    out.append(f"Remaining sections: {total - done_total}")
    out.append("```\n")

    current_phase = None
    for (phase, mkey), secs in mods.items():
        if phase != current_phase:
            current_phase = phase
            out.append(f"#### {phase}\n")
            out.append("| Module | Progress | State |")
            out.append("|---|---|---|")
        d = sum(1 for s in secs if sec_done(s))
        n = len(secs)
        if d == n:
            label = "✅ Complete"
        elif mkey == ongoing_mod:
            label = "🟡 **Current**"
        elif d > 0:
            label = "🟡 In progress"
        else:
            label = "⚪ Not started"
        out.append(f"| {short_module(secs[0]['module'])} | {d}/{n} `{bar(d, n, 10)}` | {label} |")
    out.append("")

    def plan_block(title: str, ids: list[str], checkable: bool) -> None:
        out.append(f"**{title}**\n")
        rows = [by_id[i] for i in ids if i in by_id]
        if not rows:
            out.append("- _nothing planned yet (next morning run will fill this)_")
        for s in rows:
            box = "x" if s["id"] in in_progress_ids else " "
            prefix = f"[{box}] " if checkable else ""
            out.append(f"- {prefix}{short_module(s['module'])} → {s['heading']}")
        out.append("")

    out.append("### Today's plan & next up\n")
    plan_block("Today", state.get("today_section_ids", []), True)
    plan_block("Next up", state.get("next_section_ids", []), True)

    remaining = sp.get_remaining_sections(state, sections)
    if remaining and not state.get("today_section_ids"):
        out.append(
            "**Next section in curriculum order:** "
            f"{short_module(remaining[0]['module'])} → {remaining[0]['heading']}\n"
        )

    hist = state.get("history", [])[-7:]
    out.append("### Recent history (last 7 synced days)\n")
    if hist:
        out.append("| Date (IST) | Outcome | Sections logged | Skip streak |")
        out.append("|---|---|---|---|")
        for h in reversed(hist):
            outcome = "✅ studied" if h.get("outcome") == "studied" else "❌ did not study"
            out.append(f"| {h.get('date_ist')} | {outcome} | {h.get('newly_completed_count', 0)} | {h.get('consecutive_skips', 0)} |")
    else:
        out.append("_No synced days recorded yet._")
    out.append("")
    return "\n".join(out)


def inject(path: Path, block: str) -> bool:
    text = path.read_text(encoding="utf-8")
    pat = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pat.search(text):
        print(f"warning: markers not found in {path}", file=sys.stderr)
        return False
    new = pat.sub(lambda _: f"{START}\n{block}\n{END}", text, count=1)
    if new != text:
        path.write_text(new, encoding="utf-8")
        print(f"updated {path.name}")
    else:
        print(f"no change in {path.name}")
    return True


def main() -> int:
    block = render()
    targets = sys.argv[1:] or DEFAULT_TARGETS
    ok = True
    for t in targets:
        p = Path(t)
        p = p if p.is_absolute() else sp.REPO_ROOT / p
        ok = inject(p, block) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
