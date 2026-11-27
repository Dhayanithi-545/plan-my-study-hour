"""
Academic Planning Tools for Study Planner AI Agent.
Provides three core tools:
1. get_upcoming_tasks (Read Tool)
2. calculate_study_hours (Compute Tool)
3. draft_study_plan (Draft Tool)
"""

import os
import csv
from datetime import datetime
from pathlib import Path
from typing import Optional
from langchain_core.tools import tool


def _get_csv_path() -> Path:
    """Resolve the path to the deadlines.csv file reliably."""
    candidate_paths = [
        Path("data/deadlines.csv"),
        Path(__file__).resolve().parent / "data" / "deadlines.csv",
        Path(__file__).resolve().parent / "study-planner-ai-agent" / "data" / "deadlines.csv",
        Path.cwd() / "data" / "deadlines.csv",
        Path.cwd() / "study-planner-ai-agent" / "data" / "deadlines.csv",
    ]
    for p in candidate_paths:
        if p.exists() and p.is_file():
            return p
    # Default fallback path
    return Path("data/deadlines.csv")


def _load_deadline_records():
    """Dynamically load records from deadlines.csv with safety and error handling."""
    csv_path = _get_csv_path()
    if not csv_path.exists():
        raise FileNotFoundError(f"Deadlines database not found at '{csv_path}'.")

    records = []
    required_cols = {"subject", "task", "due_date", "hours_needed", "priority", "status"}

    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
            missing = required_cols - set(reader.fieldnames or [])
            raise ValueError(f"CSV format corrupted or missing required columns: {missing}")

        for row in reader:
            try:
                # Sanitize and validate record
                record = {
                    "subject": (row.get("subject") or "").strip(),
                    "task": (row.get("task") or "").strip(),
                    "due_date": (row.get("due_date") or "").strip(),
                    "hours_needed": float(row.get("hours_needed") or 0),
                    "priority": (row.get("priority") or "Medium").strip().capitalize(),
                    "status": (row.get("status") or "pending").strip().lower(),
                }
                records.append(record)
            except (ValueError, TypeError):
                continue

    return records


@tool
def get_upcoming_tasks(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    status: Optional[str] = "pending",
    priority: Optional[str] = None,
    subject: Optional[str] = None,
) -> str:
    """Retrieve academic tasks from the deadlines dataset filtered by date range, completion status, priority, or subject."""
    try:
        # Validate date inputs if provided
        start_dt = None
        end_dt = None
        if start_date:
            try:
                start_dt = datetime.strptime(start_date.strip(), "%Y-%m-%d").date()
            except ValueError:
                return f"Error: Invalid start_date format '{start_date}'. Please provide dates in YYYY-MM-DD format."
        if end_date:
            try:
                end_dt = datetime.strptime(end_date.strip(), "%Y-%m-%d").date()
            except ValueError:
                return f"Error: Invalid end_date format '{end_date}'. Please provide dates in YYYY-MM-DD format."

        if start_dt and end_dt and start_dt > end_dt:
            return f"Error: start_date ({start_date}) cannot be after end_date ({end_date})."

        # Load records dynamically from CSV
        try:
            records = _load_deadline_records()
        except FileNotFoundError:
            return "Error: Academic deadlines database file is missing. Please ensure data/deadlines.csv exists."
        except ValueError as ve:
            return f"Error: Corrupted database - {str(ve)}"

        if not records:
            return "Notice: Academic deadlines database is currently empty."

        today = datetime.now().date()
        filtered = []

        target_status = status.strip().lower() if status else "all"
        target_priority = priority.strip().capitalize() if priority and priority.lower() != "all" else None
        target_subject = subject.strip().lower() if subject and subject.lower() != "all" else None

        for r in records:
            # Status filter
            if target_status not in ["all", "any"] and r["status"] != target_status:
                continue

            # Priority filter
            if target_priority and r["priority"] != target_priority:
                continue

            # Subject keyword filter
            if target_subject and target_subject not in r["subject"].lower():
                continue

            # Date parsing
            try:
                due_dt = datetime.strptime(r["due_date"], "%Y-%m-%d").date()
            except ValueError:
                continue

            # Date range filter
            if start_dt and due_dt < start_dt:
                continue
            if end_dt and due_dt > end_dt:
                continue

            filtered.append((due_dt, r))

        if not filtered:
            criteria_desc = []
            if status:
                criteria_desc.append(f"status='{status}'")
            if priority:
                criteria_desc.append(f"priority='{priority}'")
            if subject:
                criteria_desc.append(f"subject='{subject}'")
            if start_date or end_date:
                criteria_desc.append(f"date range={start_date or 'any'} to {end_date or 'any'}")
            crit_str = ", ".join(criteria_desc) if criteria_desc else "default criteria"
            return f"No matching academic tasks found for {crit_str}."

        # Sort tasks by due date, then by priority (High first)
        priority_rank = {"High": 1, "Medium": 2, "Low": 3}
        filtered.sort(key=lambda item: (item[0], priority_rank.get(item[1]["priority"], 4)))

        # Format short, readable output
        lines = [f"Found {len(filtered)} academic task(s):"]
        for due_dt, r in filtered:
            is_overdue = due_dt < today and r["status"] == "pending"
            tag = "[OVERDUE] " if is_overdue else ""
            lines.append(
                f"- {tag}{r['subject']}: '{r['task']}' | Due: {r['due_date']} | "
                f"Est: {r['hours_needed']}h | Priority: {r['priority']} | Status: {r['status']}"
            )

        return "\n".join(lines)

    except Exception as e:
        return f"Unexpected error while retrieving tasks: {str(e)}"


@tool
def calculate_study_hours(
    days_available: int,
    subject: Optional[str] = None,
    status: Optional[str] = "pending",
) -> str:
    """Calculate total pending study hours and required daily study hours based on available preparation days and optional subject filter."""
    try:
        # Validate preparation period
        if not isinstance(days_available, int):
            try:
                days_available = int(days_available)
            except (ValueError, TypeError):
                return "Error: Preparation days must be a valid whole number."

        if days_available <= 0:
            return f"Error: Available preparation days must be greater than zero (received {days_available})."

        # Load records dynamically
        try:
            records = _load_deadline_records()
        except FileNotFoundError:
            return "Error: Academic deadlines database file is missing."
        except ValueError as ve:
            return f"Error: Database issue - {str(ve)}"

        target_status = status.strip().lower() if status else "pending"
        target_subject = subject.strip().lower() if subject and subject.lower() != "all" else None

        matching_tasks = []
        total_hours = 0.0
        priority_breakdown = {"High": 0.0, "Medium": 0.0, "Low": 0.0}

        for r in records:
            if target_status not in ["all", "any"] and r["status"] != target_status:
                continue

            if target_subject and target_subject not in r["subject"].lower():
                continue

            matching_tasks.append(r)
            total_hours += r["hours_needed"]
            p = r["priority"]
            if p in priority_breakdown:
                priority_breakdown[p] += r["hours_needed"]

        if not matching_tasks:
            filter_info = f" for '{subject}'" if subject else ""
            return (
                f"No {target_status} tasks found{filter_info}. "
                f"Total study hours needed: 0.0 hrs. Daily study hours required: 0.0 hrs/day."
            )

        daily_hours = round(total_hours / days_available, 2)

        scope_desc = f"subject '{subject}'" if subject else "all pending subjects"
        lines = [
            f"Study Hours Calculation for {scope_desc}:",
            f"- Total Tasks: {len(matching_tasks)}",
            f"- Total Study Hours Needed: {total_hours:.1f} hours",
            f"- Available Preparation Days: {days_available} day(s)",
            f"- Recommended Average: {daily_hours:.2f} hours/day",
            f"- Hours by Priority: High: {priority_breakdown['High']:.1f}h | "
            f"Medium: {priority_breakdown['Medium']:.1f}h | Low: {priority_breakdown['Low']:.1f}h",
        ]

        if daily_hours > 8.0:
            lines.append("Warning: Required daily study time exceeds 8 hours. Consider extending preparation days or prioritizing high-priority tasks.")

        return "\n".join(lines)

    except Exception as e:
        return f"Unexpected error while calculating study hours: {str(e)}"


@tool
def draft_study_plan(
    available_daily_hours: float,
    target_days: int = 5,
    subjects_or_tasks: Optional[str] = None,
) -> str:
    """Generate a structured, actionable daily study schedule with break intervals based on available daily hours and target subjects."""
    try:
        # Validate inputs
        try:
            available_daily_hours = float(available_daily_hours)
        except (ValueError, TypeError):
            return "Error: Available daily study hours must be a valid positive number."

        try:
            target_days = int(target_days)
        except (ValueError, TypeError):
            return "Error: Target days must be a valid positive integer."

        if available_daily_hours <= 0:
            return f"Error: Available daily hours must be greater than zero (received {available_daily_hours})."

        if target_days <= 0:
            return f"Error: Target days must be greater than zero (received {target_days})."

        if available_daily_hours > 14:
            return "Error: Daily study hours should not exceed 14 hours to maintain healthy rest and focus."

        # Load pending tasks
        try:
            records = _load_deadline_records()
        except FileNotFoundError:
            return "Error: Academic deadlines database file is missing."
        except ValueError as ve:
            return f"Error: Database issue - {str(ve)}"

        # Filter pending tasks
        pending = [r for r in records if r["status"] == "pending"]

        # Filter by subjects/tasks if specified
        if subjects_or_tasks and subjects_or_tasks.strip().lower() != "all":
            keywords = [k.strip().lower() for k in subjects_or_tasks.split(",") if k.strip()]
            matched = [
                r for r in pending
                if any(k in r["subject"].lower() or k in r["task"].lower() for k in keywords)
            ]
            if matched:
                pending = matched

        if not pending:
            return "No pending academic tasks available to schedule. You are all caught up!"

        # Sort tasks by priority (High first), then due_date
        priority_rank = {"High": 1, "Medium": 2, "Low": 3}
        pending.sort(key=lambda r: (priority_rank.get(r["priority"], 4), r["due_date"]))

        # Allocate tasks across days
        total_capacity = available_daily_hours * target_days
        schedule_by_day = {day: [] for day in range(1, target_days + 1)}
        day_load = {day: 0.0 for day in range(1, target_days + 1)}

        current_day = 1
        for task in pending:
            needed = task["hours_needed"]
            while needed > 0 and current_day <= target_days:
                available_today = available_daily_hours - day_load[current_day]
                if available_today <= 0.2:
                    current_day += 1
                    continue

                chunk = min(needed, available_today)
                schedule_by_day[current_day].append({
                    "subject": task["subject"],
                    "task": task["task"],
                    "hours": round(chunk, 1),
                    "priority": task["priority"],
                    "due_date": task["due_date"],
                })
                day_load[current_day] += chunk
                needed -= chunk

                if day_load[current_day] >= available_daily_hours - 0.2:
                    current_day += 1

        # Format clean, structured draft
        lines = [
            f"### Actionable {target_days}-Day Study Plan ({available_daily_hours:.1f} hrs/day target)",
            "**Strategy**: Prioritize High-Urgency tasks first. Built-in Pomodoro breaks (50m study / 10m break).",
            "",
        ]

        scheduled_any = False
        for day in range(1, target_days + 1):
            tasks_for_day = schedule_by_day[day]
            lines.append(f"#### Day {day} (Planned: {day_load[day]:.1f}h / {available_daily_hours:.1f}h)")
            if not tasks_for_day:
                lines.append("- *Buffer & Review Period: Revise previous topics and take restful breaks.*")
            else:
                scheduled_any = True
                for t in tasks_for_day:
                    lines.append(
                        f"- [{t['priority']}] **{t['subject']}**: {t['task']} "
                        f"({t['hours']}h, Due: {t['due_date']})"
                    )
                # Break schedule recommendation
                blocks = max(1, int(round(day_load[day])))
                lines.append(
                    f"  *Break Protocol: Complete {blocks} focus block(s) of 50 min with 10 min rest. "
                    f"Take a 30 min long walk/meal break at the midpoint.*"
                )
            lines.append("")

        if not scheduled_any:
            return "Unable to distribute tasks within the given parameters."

        lines.append("---")
        lines.append("*Note: This is an advisory draft schedule. Adjust pace as needed based on your learning speed.*")
        return "\n".join(lines)

    except Exception as e:
        return f"Unexpected error while drafting study plan: {str(e)}"
