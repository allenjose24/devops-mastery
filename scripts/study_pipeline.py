#!/usr/bin/env python3
"""Repo-aware DevOps study planner & logger with Gemini, Google Calendar, and Google Tasks."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
REPO_ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = REPO_ROOT / ".github" / "study-state.json"

TOKEN_URL = "https://oauth2.googleapis.com/token"
CALENDAR_BASE = "https://www.googleapis.com/calendar/v3"
TASKS_BASE = "https://tasks.googleapis.com/tasks/v1"
GEMINI_MODEL = "gemini-2.5-flash"


def sanitize_text(value: str, max_len: int = 500) -> str:
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(value or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:48] or "section"


def module_prefix_key(module_stem: str) -> str:
    """Return a normalized prefix like 'module-1' or 'module-2'."""
    m = re.match(r"^module[\s_-]*(\d+[a-z]?)", module_stem.strip(), re.I)
    if m:
        return f"module-{m.group(1).lower()}"
    return slugify(module_stem)


def natural_sort_key(path: Path) -> list[Any]:
    parts = re.split(r"(\d+)", str(path).lower())
    return [int(p) if p.isdigit() else p for p in parts]


def http_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 25,
    retries: int = 3,
) -> dict[str, Any]:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"

    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            last_err = exc
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                pass
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"HTTP {exc.code} on {method} {url}: {body}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Request failed for {method} {url}: {exc}") from exc

    raise RuntimeError(f"Request failed after retries: {last_err}")


def get_google_access_token() -> str:
    client_id = os.environ["GOOGLE_CLIENT_ID"].strip()
    client_secret = os.environ["GOOGLE_CLIENT_SECRET"].strip()
    refresh_token = os.environ["GOOGLE_REFRESH_TOKEN"].strip()

    body = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")

    last_err: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                TOKEN_URL,
                data=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                token = data.get("access_token")
                if not token:
                    raise RuntimeError("Missing access_token in Google OAuth response")
                return token
        except Exception as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Google OAuth token refresh failed: {exc}") from exc

    raise RuntimeError(f"Google OAuth token refresh failed: {last_err}")


def extract_mindmap_branches(lines: list[str]) -> list[tuple[str, int]]:
    """Extract top-level numbered branches (e.g., '├── 1. Linux Landscape') from the Mindmap tree."""
    branches: list[tuple[str, int]] = []
    in_code_block = False

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue

        if in_code_block:
            match = re.match(r"^[├└]──\s+(\d+(?:\.\d+)?[A-Za-z]?\.\s+.+)$", line.rstrip())
            if match:
                raw_title = match.group(1)
                clean_title = re.sub(r"\s+\[[A-Z0-9: _/-]+\]\s*$", "", raw_title).strip()
                clean_title = sanitize_text(clean_title, 140)
                if clean_title:
                    branches.append((clean_title, idx))

    return branches


def parse_syllabus(repo_root: Path) -> list[dict[str, Any]]:
    """Dynamically scan Phase* directories and Modules/*.md Mindmap branches."""
    phase_dirs = sorted(
        [p for p in repo_root.iterdir() if p.is_dir() and re.match(r"^phase\b", p.name, re.I)],
        key=natural_sort_key,
    )

    sections: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for phase_dir in phase_dirs:
        phase_name = sanitize_text(phase_dir.name, 120)
        phase_slug = slugify(phase_name)
        modules_dir = phase_dir / "Modules"
        if not modules_dir.is_dir():
            continue

        md_files = sorted(
            [f for f in modules_dir.iterdir() if f.is_file() and f.suffix.lower() == ".md"],
            key=natural_sort_key,
        )

        for md_file in md_files:
            rel_path = md_file.relative_to(repo_root).as_posix()
            lines = md_file.read_text(encoding="utf-8", errors="replace").splitlines()
            module_name = sanitize_text(md_file.stem, 140)
            mod_slug = slugify(md_file.stem)
            mod_key = module_prefix_key(md_file.stem)

            branches = extract_mindmap_branches(lines)
            if not branches:
                in_code = False
                for idx, line in enumerate(lines):
                    st = line.strip()
                    if st.startswith("```"):
                        in_code = not in_code
                        continue
                    if in_code:
                        continue
                    if st.startswith("## "):
                        h = sanitize_text(st[3:], 140)
                        if h and not re.match(r"^0\.\s*how to use", h, re.I) and "portability note" not in h.lower():
                            branches.append((h, idx))

            for b_idx, (branch_title, line_no) in enumerate(branches):
                base_id = f"{phase_slug}:{mod_slug}:{b_idx + 1}-{slugify(branch_title)}"
                sec_id = base_id
                if sec_id in seen_ids:
                    digest = hashlib.sha1(f"{rel_path}:{line_no}:{branch_title}".encode()).hexdigest()[:6]
                    sec_id = f"{base_id}-{digest}"
                seen_ids.add(sec_id)

                sections.append(
                    {
                        "id": sec_id,
                        "phase": phase_name,
                        "phase_slug": phase_slug,
                        "module": module_name,
                        "module_slug": mod_slug,
                        "module_key": mod_key,
                        "heading": branch_title,
                        "file": rel_path,
                        "line": line_no,
                    }
                )

    return sections


def load_state() -> dict[str, Any]:
    default_state: dict[str, Any] = {
        "version": 2,
        "completed_phases": [],
        "completed_modules": [],
        "ongoing_phase": None,
        "ongoing_module": None,
        "completed_in_ongoing_module": [],
        "consecutive_skips": 0,
        "streak_alert": False,
        "active_date_ist": None,
        "today_section_ids": [],
        "next_section_ids": [],
        "morning_event_id": None,
        "evening_event_id": None,
        "subtask_to_section": {},
        "last_sync_summary": None,
        "history": [],
    }
    if not STATE_PATH.exists():
        return default_state
    data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    for k, v in default_state.items():
        data.setdefault(k, v)
    return data


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def is_module_completed(sec: dict[str, Any], completed_modules: set[str]) -> bool:
    candidates = {
        sec["module_key"].lower(),
        sec["module_slug"].lower(),
        sec["module_key"].replace("module-", "").lower(),
    }
    return any(m.strip().lower() in candidates for m in completed_modules)


def is_phase_completed(sec: dict[str, Any], completed_phases: set[str]) -> bool:
    candidates = {
        sec["phase_slug"].lower(),
        sec["phase"].strip().lower(),
    }
    return bool(candidates & {p.strip().lower() for p in completed_phases})


def get_remaining_sections(state: dict[str, Any], sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    completed_phases = set(state.get("completed_phases", []))
    completed_modules = set(state.get("completed_modules", []))
    completed_in_ongoing = set(state.get("completed_in_ongoing_module", []))

    remaining: list[dict[str, Any]] = []
    for sec in sections:
        if is_phase_completed(sec, completed_phases):
            continue
        if is_module_completed(sec, completed_modules):
            continue
        if sec["id"] in completed_in_ongoing:
            continue
        remaining.append(sec)
    return remaining


def sync_ongoing_pointers(state: dict[str, Any], sections: list[dict[str, Any]]) -> None:
    """Keep ongoing_phase and ongoing_module aligned with the first uncompleted section."""
    remaining = get_remaining_sections(state, sections)
    if remaining:
        state["ongoing_phase"] = remaining[0]["phase_slug"]
        state["ongoing_module"] = remaining[0]["module_key"]


def deterministic_selection(
    remaining_sections: list[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    today_ids = [s["id"] for s in remaining_sections[:4]]
    used = set(today_ids)
    next_ids = [s["id"] for s in remaining_sections if s["id"] not in used][:5]
    return today_ids, next_ids


def get_focused_file_excerpts(
    sections: list[dict[str, Any]], candidate_ids: list[str], max_files: int = 2
) -> dict[str, str]:
    """Read full text of at most 1-2 relevant markdown files for lean AI context."""
    by_id = {s["id"]: s for s in sections}
    selected_files: list[str] = []
    for sid in candidate_ids:
        sec = by_id.get(sid)
        if sec and sec["file"] not in selected_files:
            selected_files.append(sec["file"])
            if len(selected_files) >= max_files:
                break

    excerpts: dict[str, str] = {}
    for rel_file in selected_files:
        full_path = REPO_ROOT / rel_file
        if full_path.is_file():
            content = full_path.read_text(encoding="utf-8", errors="replace")
            excerpts[rel_file] = content[:14000]
    return excerpts


def call_gemini_plan(
    all_sections: list[dict[str, Any]],
    remaining_sections: list[dict[str, Any]],
    consecutive_skips: int,
    open_tasks: list[str],
) -> dict[str, Any]:
    today_fallback, next_fallback = deterministic_selection(remaining_sections)
    fallback_result = {
        "today_section_ids": today_fallback,
        "next_section_ids": next_fallback,
        "morning_focus": "Work through today's selected mindmap branches and verify key commands hands-on.",
        "evening_prompt": "Check off completed section subtasks in Google Tasks and note one takeaway.",
    }

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not remaining_sections:
        return fallback_result

    candidate_pool = remaining_sections[:16]
    excerpts = get_focused_file_excerpts(
        all_sections, [s["id"] for s in candidate_pool[:8]], max_files=2
    )

    outline_compact = [
        {
            "id": s["id"],
            "phase": s["phase"],
            "module": s["module"],
            "heading": s["heading"],
        }
        for s in candidate_pool
    ]

    prompt = {
        "instruction": (
            "You are planning a daily DevOps study session in strict curriculum order. "
            "Select up to 4 or 5 contiguous sections (max 5) from the start of remaining_sections for today_section_ids, "
            "and up to 5 immediately following uncompleted sections for next_section_ids (crossing into the next module/phase if needed). "
            "today_section_ids and next_section_ids MUST NOT overlap."
        ),
        "consecutive_skips": consecutive_skips,
        "open_study_tasks": open_tasks[:10],
        "remaining_sections": outline_compact,
        "focused_file_excerpts": excerpts,
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={urllib.parse.quote(api_key)}"
    payload = {
        "contents": [{"parts": [{"text": json.dumps(prompt)}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "today_section_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "next_section_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "morning_focus": {"type": "STRING"},
                    "evening_prompt": {"type": "STRING"},
                },
                "required": [
                    "today_section_ids",
                    "next_section_ids",
                    "morning_focus",
                    "evening_prompt",
                ],
            },
        },
    }

    try:
        res = http_json("POST", url, payload=payload, timeout=25, retries=2)
        raw_text = (
            res.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        parsed = json.loads(raw_text)
        valid_ids = {s["id"] for s in candidate_pool}

        clean_today: list[str] = []
        for sid in parsed.get("today_section_ids", []):
            if sid in valid_ids and sid not in clean_today and len(clean_today) < 5:
                clean_today.append(sid)

        if not clean_today and candidate_pool:
            clean_today = [s["id"] for s in candidate_pool[:4]]

        used = set(clean_today)
        clean_next: list[str] = []
        for sid in parsed.get("next_section_ids", []):
            if sid in valid_ids and sid not in used and len(clean_next) < 5:
                clean_next.append(sid)
                used.add(sid)

        if not clean_next:
            clean_next = [s["id"] for s in candidate_pool if s["id"] not in used][:5]

        return {
            "today_section_ids": clean_today,
            "next_section_ids": clean_next,
            "morning_focus": sanitize_text(parsed.get("morning_focus", ""), 320)
            or fallback_result["morning_focus"],
            "evening_prompt": sanitize_text(parsed.get("evening_prompt", ""), 260)
            or fallback_result["evening_prompt"],
        }
    except Exception as exc:
        print(f"Gemini fallback triggered: {exc}", file=sys.stderr)
        return fallback_result


def resolve_task_list_id(token: str, list_name: str) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{TASKS_BASE}/users/@me/lists?maxResults=100"
    data = http_json("GET", url, headers=headers)
    for item in data.get("items", []):
        if item.get("title", "").strip().lower() == list_name.strip().lower():
            return item["id"]
    created = http_json(
        "POST",
        f"{TASKS_BASE}/users/@me/lists",
        headers=headers,
        payload={"title": sanitize_text(list_name, 100) or "DevOps Study"},
    )
    return created["id"]


def clear_all_tasks_in_list(token: str, list_id: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    page_token: str | None = None
    while True:
        q = "showCompleted=true&showHidden=true&maxResults=100"
        if page_token:
            q += f"&pageToken={urllib.parse.quote(page_token)}"
        data = http_json("GET", f"{TASKS_BASE}/lists/{urllib.parse.quote(list_id)}/tasks?{q}", headers=headers)
        for task in data.get("items", []):
            tid = task.get("id")
            if tid:
                try:
                    http_json(
                        "DELETE",
                        f"{TASKS_BASE}/lists/{urllib.parse.quote(list_id)}/tasks/{urllib.parse.quote(tid)}",
                        headers=headers,
                    )
                except RuntimeError:
                    pass
        page_token = data.get("nextPageToken")
        if not page_token:
            break


def populate_google_tasks_checklist(
    token: str,
    list_id: str,
    sections_by_id: dict[str, dict[str, Any]],
    today_ids: list[str],
    next_ids: list[str],
) -> dict[str, str]:
    """Create Module main tasks + section subtasks (<=10 total, deduplicated) + 'Didn't study today' main task."""
    clear_all_tasks_in_list(token, list_id)
    headers = {"Authorization": f"Bearer {token}"}
    encoded_list = urllib.parse.quote(list_id)

    seen_sids: set[str] = set()
    combined: list[tuple[str, str]] = []
    for sid in today_ids[:5]:
        if sid not in seen_sids:
            combined.append(("Today", sid))
            seen_sids.add(sid)
    for sid in next_ids[:5]:
        if sid not in seen_sids and len(combined) < 10:
            combined.append(("Next", sid))
            seen_sids.add(sid)

    module_task_ids: dict[str, str] = {}
    last_top_task_id: str | None = None
    last_subtask_by_parent: dict[str, str] = {}
    subtask_to_section: dict[str, str] = {}

    for tag, sid in combined:
        sec = sections_by_id.get(sid)
        if not sec:
            continue
        mod_title = sanitize_text(sec["module"], 120)
        if mod_title not in module_task_ids:
            params = ""
            if last_top_task_id:
                params = f"?previous={urllib.parse.quote(last_top_task_id)}"
            parent_task = http_json(
                "POST",
                f"{TASKS_BASE}/lists/{encoded_list}/tasks{params}",
                headers=headers,
                payload={"title": mod_title},
            )
            parent_id = parent_task["id"]
            module_task_ids[mod_title] = parent_id
            last_top_task_id = parent_id

        parent_id = module_task_ids[mod_title]
        sub_params = f"?parent={urllib.parse.quote(parent_id)}"
        if parent_id in last_subtask_by_parent:
            sub_params += f"&previous={urllib.parse.quote(last_subtask_by_parent[parent_id])}"

        sub_title = sanitize_text(f"[{tag}] {sec['heading']}", 150)
        sub_task = http_json(
            "POST",
            f"{TASKS_BASE}/lists/{encoded_list}/tasks{sub_params}",
            headers=headers,
            payload={"title": sub_title, "notes": f"section_id:{sid}"},
        )
        sub_id = sub_task["id"]
        last_subtask_by_parent[parent_id] = sub_id
        subtask_to_section[sub_id] = sid

    skip_params = ""
    if last_top_task_id:
        skip_params = f"?previous={urllib.parse.quote(last_top_task_id)}"
    http_json(
        "POST",
        f"{TASKS_BASE}/lists/{encoded_list}/tasks{skip_params}",
        headers=headers,
        payload={"title": "Didn't study today"},
    )

    return subtask_to_section


def upsert_calendar_event(
    token: str,
    calendar_id: str,
    existing_event_id: str | None,
    summary: str,
    description: str,
    start_ist: dt.datetime,
    duration_minutes: int = 30,
) -> str:
    headers = {"Authorization": f"Bearer {token}"}
    end_ist = start_ist + dt.timedelta(minutes=duration_minutes)
    body = {
        "summary": sanitize_text(summary, 200),
        "description": description[:4000],
        "start": {"dateTime": start_ist.isoformat(), "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": end_ist.isoformat(), "timeZone": "Asia/Kolkata"},
    }
    enc_cal = urllib.parse.quote(calendar_id)

    if existing_event_id:
        try:
            updated = http_json(
                "PATCH",
                f"{CALENDAR_BASE}/calendars/{enc_cal}/events/{urllib.parse.quote(existing_event_id)}",
                headers=headers,
                payload=body,
            )
            if updated.get("id"):
                return updated["id"]
        except RuntimeError:
            pass

    created = http_json(
        "POST",
        f"{CALENDAR_BASE}/calendars/{enc_cal}/events",
        headers=headers,
        payload=body,
    )
    return created["id"]


def run_morning(state: dict[str, Any], sections: list[dict[str, Any]]) -> None:
    now_ist = dt.datetime.now(IST)
    today_str = now_ist.date().isoformat()
    sync_ongoing_pointers(state, sections)
    remaining_sections = get_remaining_sections(state, sections)
    sections_by_id = {s["id"]: s for s in sections}

    token = get_google_access_token()
    calendar_id = os.environ["GOOGLE_CALENDAR_ID"].strip()
    task_list_name = os.environ.get("GOOGLE_TASK_LIST_NAME", "DevOps Study").strip() or "DevOps Study"
    list_id = resolve_task_list_id(token, task_list_name)

    plan = call_gemini_plan(
        all_sections=sections,
        remaining_sections=remaining_sections,
        consecutive_skips=int(state.get("consecutive_skips", 0)),
        open_tasks=[],
    )

    today_ids = plan["today_section_ids"][:5]
    next_ids = [sid for sid in plan["next_section_ids"] if sid not in set(today_ids)][:5]

    subtask_map = populate_google_tasks_checklist(
        token=token,
        list_id=list_id,
        sections_by_id=sections_by_id,
        today_ids=today_ids,
        next_ids=next_ids,
    )

    today_bullets = [
        f"- [{sections_by_id[sid]['module']}] {sections_by_id[sid]['heading']}"
        for sid in today_ids
        if sid in sections_by_id
    ]
    next_bullets = [
        f"- [{sections_by_id[sid]['module']}] {sections_by_id[sid]['heading']}"
        for sid in next_ids
        if sid in sections_by_id
    ]

    streak_banner = ""
    if int(state.get("consecutive_skips", 0)) >= 3:
        streak_banner = "ALERT: You are growing dumb..! (3+ consecutive days skipped)\n\n"

    desc_lines = [
        streak_banner.strip(),
        f"Focus: {plan['morning_focus']}",
        "",
        "Today's Target Sections (up to 5):",
        *(today_bullets or ["- None remaining"]),
        "",
        "Next Up Preview (up to 5, across modules if next):",
        *(next_bullets or ["- None"]),
        "",
        f"Checklist ready in Google Tasks list '{task_list_name}'. Evening log reminder at 9:00 PM IST; final sync at 11:50 PM IST.",
    ]
    description = "\n".join([line for line in desc_lines if line is not None]).strip()

    first_mod = sections_by_id[today_ids[0]]["module"] if today_ids and today_ids[0] in sections_by_id else "Syllabus"
    title_prefix = "You are growing dumb..! | " if int(state.get("consecutive_skips", 0)) >= 3 else ""
    summary = f"{title_prefix}Study: {first_mod} ({len(today_ids)} sections)"

    start_11am = now_ist.replace(hour=11, minute=0, second=0, microsecond=0)
    prev_morning_id = state.get("morning_event_id") if state.get("active_date_ist") == today_str else None
    event_id = upsert_calendar_event(token, calendar_id, prev_morning_id, summary, description, start_11am, 30)

    state["active_date_ist"] = today_str
    state["today_section_ids"] = today_ids
    state["next_section_ids"] = next_ids
    state["morning_event_id"] = event_id
    state["subtask_to_section"] = subtask_map
    save_state(state)
    print(f"Morning run complete for {today_str}: {len(today_ids)} today, {len(next_ids)} next.")


def run_evening_reminder(state: dict[str, Any], sections: list[dict[str, Any]]) -> None:
    now_ist = dt.datetime.now(IST)
    today_str = now_ist.date().isoformat()
    sections_by_id = {s["id"]: s for s in sections}

    token = get_google_access_token()
    calendar_id = os.environ["GOOGLE_CALENDAR_ID"].strip()
    task_list_name = os.environ.get("GOOGLE_TASK_LIST_NAME", "DevOps Study").strip() or "DevOps Study"

    skips = int(state.get("consecutive_skips", 0))
    alert_active = skips >= 3 or bool(state.get("streak_alert", False))

    today_ids = state.get("today_section_ids", [])[:5]
    next_ids = state.get("next_section_ids", [])[:5]

    lines = []
    if alert_active:
        lines.append("You are growing dumb..! (3+ consecutive days skipped — log at least one section today!)")
        lines.append("")
    lines.append(f"Open Google Tasks -> '{task_list_name}' and check off what you finished today (or mark 'Didn't study today').")
    lines.append("Final automated sync runs at 11:50 PM IST today.")
    lines.append("")

    if today_ids:
        lines.append("Planned Today:")
        for sid in today_ids:
            sec = sections_by_id.get(sid)
            if sec:
                lines.append(f"- [{sec['module']}] {sec['heading']}")
        lines.append("")

    if next_ids:
        lines.append("Next 5 Upcoming (can also check off if studied ahead):")
        for sid in next_ids:
            sec = sections_by_id.get(sid)
            if sec:
                lines.append(f"- [{sec['module']}] {sec['heading']}")

    summary = (
        "You are growing dumb..! Log Study Progress (9 PM Reminder)"
        if alert_active
        else "Log Today's Study Progress (9 PM Reminder)"
    )
    start_9pm = now_ist.replace(hour=21, minute=0, second=0, microsecond=0)
    prev_evening_id = state.get("evening_event_id") if state.get("active_date_ist") == today_str else None
    event_id = upsert_calendar_event(
        token, calendar_id, prev_evening_id, summary, "\n".join(lines).strip(), start_9pm, 20
    )

    state["active_date_ist"] = today_str
    state["evening_event_id"] = event_id
    save_state(state)
    print(f"Evening 9 PM reminder updated for {today_str} (alert_active={alert_active}).")


def rollover_completed_modules_and_phases(state: dict[str, Any], sections: list[dict[str, Any]]) -> None:
    completed_phases = set(state.get("completed_phases", []))
    completed_modules = set(state.get("completed_modules", []))
    completed_in_ongoing = set(state.get("completed_in_ongoing_module", []))

    # Group non-completed phases/modules to see if any module is now 100% done
    by_module: dict[tuple[str, str], list[str]] = {}
    for sec in sections:
        if is_phase_completed(sec, completed_phases) or is_module_completed(sec, completed_modules):
            continue
        by_module.setdefault((sec["phase_slug"], sec["module_key"]), []).append(sec["id"])

    for (p_slug, m_key), mod_sec_ids in by_module.items():
        if mod_sec_ids and all(sid in completed_in_ongoing for sid in mod_sec_ids):
            if m_key not in completed_modules:
                completed_modules.add(m_key)
            for sid in mod_sec_ids:
                completed_in_ongoing.discard(sid)

    # Check if all modules in any active phase are now completed
    by_phase: dict[str, set[str]] = {}
    for sec in sections:
        if is_phase_completed(sec, completed_phases):
            continue
        by_phase.setdefault(sec["phase_slug"], set()).add(sec["module_key"])

    for p_slug, mod_keys in by_phase.items():
        if mod_keys and all(
            any(mk.lower() in {m.lower(), m.lower().replace("module-", "")} for m in completed_modules)
            for mk in mod_keys
        ):
            completed_phases.add(p_slug)

    state["completed_phases"] = sorted(completed_phases)
    state["completed_modules"] = sorted(completed_modules)
    state["completed_in_ongoing_module"] = sorted(completed_in_ongoing)
    sync_ongoing_pointers(state, sections)


def run_evening_sync(state: dict[str, Any], sections: list[dict[str, Any]]) -> None:
    now_ist = dt.datetime.now(IST)
    today_str = now_ist.date().isoformat()
    sections_by_id = {s["id"]: s for s in sections}

    token = get_google_access_token()
    task_list_name = os.environ.get("GOOGLE_TASK_LIST_NAME", "DevOps Study").strip() or "DevOps Study"
    list_id = resolve_task_list_id(token, task_list_name)

    headers = {"Authorization": f"Bearer {token}"}
    items: list[dict[str, Any]] = []
    page_token: str | None = None
    while True:
        q = "showCompleted=true&showHidden=true&maxResults=100"
        if page_token:
            q += f"&pageToken={urllib.parse.quote(page_token)}"
        data = http_json("GET", f"{TASKS_BASE}/lists/{urllib.parse.quote(list_id)}/tasks?{q}", headers=headers)
        items.extend(data.get("items", []))
        page_token = data.get("nextPageToken")
        if not page_token:
            break

    subtask_map: dict[str, str] = state.get("subtask_to_section", {})
    completed_modules = set(state.get("completed_modules", []))
    completed_phases = set(state.get("completed_phases", []))
    completed_in_ongoing = set(state.get("completed_in_ongoing_module", []))
    newly_completed: list[str] = []
    did_not_study_checked = False

    for task in items:
        title = (task.get("title") or "").strip().lower()
        status = (task.get("status") or "").strip().lower()
        tid = task.get("id", "")
        if title == "didn't study today" and status == "completed":
            did_not_study_checked = True
        if status == "completed" and tid in subtask_map:
            sid = subtask_map[tid]
            sec = sections_by_id.get(sid)
            if sec and not is_phase_completed(sec, completed_phases) and not is_module_completed(sec, completed_modules):
                if sid not in completed_in_ongoing:
                    completed_in_ongoing.add(sid)
                    newly_completed.append(sid)

    if newly_completed and not did_not_study_checked:
        state["completed_in_ongoing_module"] = sorted(completed_in_ongoing)
        rollover_completed_modules_and_phases(state, sections)
        state["consecutive_skips"] = 0
        state["streak_alert"] = False
        outcome = "studied"
        summary_msg = f"Logged {len(newly_completed)} completed section(s) on {today_str}."
    else:
        skips = int(state.get("consecutive_skips", 0)) + 1
        state["consecutive_skips"] = skips
        state["streak_alert"] = skips >= 3
        outcome = "did_not_study"
        if skips >= 3:
            summary_msg = f"Did not study on {today_str} ({skips} straight days). You are growing dumb..!"
        else:
            summary_msg = f"Did not study on {today_str} ({skips} consecutive skip(s))."

    history = state.get("history", [])
    history.append(
        {
            "date_ist": today_str,
            "outcome": outcome,
            "newly_completed_count": len(newly_completed),
            "newly_completed_ids": newly_completed,
            "consecutive_skips": state["consecutive_skips"],
        }
    )
    state["history"] = history[-90:]
    state["last_sync_summary"] = summary_msg

    remaining_sections = get_remaining_sections(state, sections)
    plan = call_gemini_plan(
        all_sections=sections,
        remaining_sections=remaining_sections,
        consecutive_skips=int(state["consecutive_skips"]),
        open_tasks=[],
    )
    next_day_today = plan["today_section_ids"][:5]
    next_day_upcoming = [sid for sid in plan["next_section_ids"] if sid not in set(next_day_today)][:5]
    new_subtask_map = populate_google_tasks_checklist(
        token=token,
        list_id=list_id,
        sections_by_id=sections_by_id,
        today_ids=next_day_today,
        next_ids=next_day_upcoming,
    )
    state["today_section_ids"] = next_day_today
    state["next_section_ids"] = next_day_upcoming
    state["subtask_to_section"] = new_subtask_map

    save_state(state)
    print(summary_msg)


def main() -> int:
    mode = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    if mode not in {"morning", "evening_reminder", "evening_sync"}:
        print("Usage: study_pipeline.py [morning|evening_reminder|evening_sync]", file=sys.stderr)
        return 2

    sections = parse_syllabus(REPO_ROOT)
    state = load_state()
    sync_ongoing_pointers(state, sections)

    if mode == "morning":
        run_morning(state, sections)
    elif mode == "evening_reminder":
        run_evening_reminder(state, sections)
    elif mode == "evening_sync":
        run_evening_sync(state, sections)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
