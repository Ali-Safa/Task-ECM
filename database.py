"""
C&EM Task Board — Database Layer
SQLite backend with scoring engine, multi-assignee, and phase tracking.
"""
import sqlite3
from datetime import datetime, date
from pathlib import Path
import sys
import os

# Determine the base path for the database
if getattr(sys, 'frozen', False):
    # If the application is run as a bundle (e.g., PyInstaller)
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

DB_PATH = Path(application_path) / "project.db"


def get_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS team_members (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            role        TEXT NOT NULL DEFAULT 'Developer',
            email       TEXT UNIQUE NOT NULL,
            phone       TEXT DEFAULT '',
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS projects (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            description TEXT DEFAULT '',
            status      TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','on_hold','completed','archived')),
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS tasks (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    title         TEXT NOT NULL,
                    description   TEXT DEFAULT '',
                    source        TEXT DEFAULT '',
                    task_order    TEXT DEFAULT '',
                    issue_date    TEXT,
                    severity      INTEGER DEFAULT 1 CHECK(severity BETWEEN 1 AND 5),
                    importance    INTEGER DEFAULT 1 CHECK(importance BETWEEN 1 AND 5),
                    priority      TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low','medium','high','urgent')),
                    status        TEXT NOT NULL DEFAULT 'todo' CHECK(status IN ('todo','in_progress','review','on_hold','cancel','done')),
                    project_id    INTEGER REFERENCES projects(id) ON DELETE SET NULL,
                    created_by    INTEGER REFERENCES team_members(id) ON DELETE SET NULL,
                    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
                    completed_at  TEXT,
                    deadline      TEXT
                );

        CREATE TABLE IF NOT EXISTS task_assignments (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id           INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            member_id         INTEGER NOT NULL REFERENCES team_members(id) ON DELETE CASCADE,
            share_percentage  REAL NOT NULL DEFAULT 100 CHECK(share_percentage > 0 AND share_percentage <= 100),
            UNIQUE(task_id, member_id)
        );

        CREATE TABLE IF NOT EXISTS task_phases (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            phase_number    INTEGER NOT NULL CHECK(phase_number BETWEEN 1 AND 3),
            deadline_date   TEXT NOT NULL,
            completion_date TEXT,
            score           REAL CHECK(score IS NULL OR (score >= 0 AND score <= 100)),
            UNIQUE(task_id, phase_number)
        );
    """)
    conn.commit()
    conn.close()


# ── Team Members ──────────────────────────────────────────────────────

def get_team_members():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM team_members ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_team_member(name, role, email, phone=""):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO team_members (name, role, email, phone) VALUES (?, ?, ?, ?)",
        (name, role, email, phone),
    )
    conn.commit()
    mid = cur.lastrowid
    conn.close()
    return mid


def update_team_member(member_id, name, role, email, phone):
    conn = get_connection()
    conn.execute(
        "UPDATE team_members SET name=?, role=?, email=?, phone=? WHERE id=?",
        (name, role, email, phone, member_id),
    )
    conn.commit()
    conn.close()


def delete_team_member(member_id):
    conn = get_connection()
    conn.execute("DELETE FROM team_members WHERE id = ?", (member_id,))
    conn.commit()
    conn.close()


# ── Projects ──────────────────────────────────────────────────────────

def get_projects():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_project(name, description, status="active"):
    conn = get_connection()
    cur = conn.execute(
        "INSERT INTO projects (name, description, status) VALUES (?, ?, ?)",
        (name, description, status),
    )
    conn.commit()
    pid = cur.lastrowid
    conn.close()
    return pid


def update_project(pid, name, description, status):
    conn = get_connection()
    conn.execute(
        "UPDATE projects SET name=?, description=?, status=? WHERE id=?",
        (name, description, status, pid),
    )
    conn.commit()
    conn.close()


def delete_project(pid):
    conn = get_connection()
    conn.execute("DELETE FROM projects WHERE id = ?", (pid,))
    conn.commit()
    conn.close()


# ── Tasks ─────────────────────────────────────────────────────────────

def get_tasks(filters=None):
    conn = get_connection()
    query = """
        SELECT
            t.*,
            p.name AS project_name,
            (SELECT GROUP_CONCAT(m.name || ' (' || ta.share_percentage || '%)', ', ')
             FROM task_assignments ta
             JOIN team_members m ON m.id = ta.member_id
             WHERE ta.task_id = t.id) AS assignees_str,
            (SELECT COUNT(*) FROM task_phases tp WHERE tp.task_id = t.id) AS phase_count
        FROM tasks t
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE 1=1
    """
    params = []
    if filters:
        for key in ("status", "priority", "project_id", "source"):
            if key in filters and filters[key] and filters[key] != "all":
                query += f" AND t.{key} = ?"
                params.append(filters[key])
        if "assigned_to" in filters and filters["assigned_to"]:
            query += " AND t.id IN (SELECT task_id FROM task_assignments WHERE member_id = ?)"
            params.append(filters["assigned_to"])
        if "search" in filters and filters["search"]:
            query += " AND (t.title LIKE ? OR t.description LIKE ? OR t.source LIKE ?)"
            term = f"%{filters['search']}%"
            params.extend([term, term, term])

    query += " ORDER BY t.created_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_task_detail(task_id):
    """Fetch a single task with all assignments and phases."""
    conn = get_connection()
    task = conn.execute("""
        SELECT t.*, p.name AS project_name
        FROM tasks t
        LEFT JOIN projects p ON t.project_id = p.id
        WHERE t.id = ?
    """, (task_id,)).fetchone()
    if not task:
        conn.close()
        return None
    task = dict(task)

    task["assignments"] = [dict(r) for r in conn.execute(
        "SELECT * FROM task_assignments WHERE task_id = ?", (task_id,)
    ).fetchall()]

    task["phases"] = [dict(r) for r in conn.execute(
        "SELECT * FROM task_phases WHERE task_id = ? ORDER BY phase_number", (task_id,)
    ).fetchall()]

    conn.close()
    return task


def add_task(title, description, source, task_order, issue_date,
             severity, importance, priority, status, project_id, created_by, deadline):
    conn = get_connection()
    cur = conn.execute(
        """INSERT INTO tasks (title, description, source, task_order, issue_date,
           severity, importance, priority, status, project_id, created_by, deadline)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (title, description, source, task_order, issue_date,
         severity, importance, priority, status, project_id, created_by, deadline),
    )
    conn.commit()
    tid = cur.lastrowid
    conn.close()
    return tid


def update_task(task_id, title, description, source, task_order, issue_date,
                severity, importance, priority, status, project_id, deadline):
    conn = get_connection()
    completed_at = datetime.now().isoformat() if status == "done" else None
    conn.execute(
        """UPDATE tasks SET title=?, description=?, source=?, task_order=?, issue_date=?,
           severity=?, importance=?, priority=?, status=?, project_id=?, deadline=?, completed_at=?
           WHERE id=?""",
        (title, description, source, task_order, issue_date,
         severity, importance, priority, status, project_id, deadline, completed_at, task_id),
    )
    conn.commit()
    conn.close()


def delete_task(task_id):
    conn = get_connection()
    conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()


# ── Task Assignments ──────────────────────────────────────────────────

def set_task_assignments(task_id, assignments):
    """Replace all assignments for a task. assignments = [(member_id, share%), ...]"""
    conn = get_connection()
    conn.execute("DELETE FROM task_assignments WHERE task_id = ?", (task_id,))
    for member_id, share in assignments:
        conn.execute(
            "INSERT INTO task_assignments (task_id, member_id, share_percentage) VALUES (?, ?, ?)",
            (task_id, member_id, share),
        )
    conn.commit()
    conn.close()


# ── Task Phases ───────────────────────────────────────────────────────

def set_task_phases(task_id, phases):
    """Replace all phases. phases = [(phase_num, deadline_date), ...] up to 3."""
    conn = get_connection()
    conn.execute("DELETE FROM task_phases WHERE task_id = ?", (task_id,))
    for phase_num, deadline_date in phases:
        conn.execute(
            "INSERT INTO task_phases (task_id, phase_number, deadline_date) VALUES (?, ?, ?)",
            (task_id, phase_num, deadline_date),
        )
    conn.commit()
    conn.close()


def complete_phase(phase_id, completion_date, score):
    conn = get_connection()
    conn.execute(
        "UPDATE task_phases SET completion_date=?, score=? WHERE id=?",
        (completion_date, score, phase_id),
    )
    conn.commit()
    conn.close()


# ── Scoring Engine ────────────────────────────────────────────────────

def compute_task_score(task_id):
    """
    Final score per task:
      Severity(1-5) * Importance(1-5) * (avg_phase_score/100) *
      (2 - delay_days / allowable_days) / 50
    """
    task = get_task_detail(task_id)
    if not task:
        return None

    # Need all phases completed with scores
    phases = task.get("phases", [])
    if not phases:
        return None

    completed = [p for p in phases if p["score"] is not None]
    if not completed:
        return None

    avg_phase_score = sum(p["score"] for p in completed) / len(completed)

    # Allowable period: issue_date to last phase deadline
    issue = task.get("issue_date")
    if not issue:
        return None
    try:
        issue_dt = datetime.strptime(issue, "%Y-%m-%d").date()
    except ValueError:
        return None

    last_deadline_str = max(p["deadline_date"] for p in phases)
    try:
        last_deadline_dt = datetime.strptime(last_deadline_str, "%Y-%m-%d").date()
    except ValueError:
        return None

    allowable_days = (last_deadline_dt - issue_dt).days
    if allowable_days <= 0:
        allowable_days = 1

    # Count delay days across all phases
    total_delay = 0
    for p in phases:
        if p["completion_date"] and p["deadline_date"]:
            try:
                comp = datetime.strptime(p["completion_date"], "%Y-%m-%d").date()
                dead = datetime.strptime(p["deadline_date"], "%Y-%m-%d").date()
                delay = (comp - dead).days
                if delay > 0:
                    total_delay += delay
            except ValueError:
                pass

    # Clamp (2 - delay/allowable) to [0, 2]
    delay_factor = 2 - (total_delay / allowable_days)
    delay_factor = max(0.0, min(2.0, delay_factor))

    score = (
        task["severity"]
        * task["importance"]
        * (avg_phase_score / 100.0)
        * delay_factor
        / 50.0
    )
    return round(score, 4)


def compute_person_score(member_id, task_id):
    """Score a person gets from one task = task_score * (share/100)."""
    task_score = compute_task_score(task_id)
    if task_score is None:
        return None

    conn = get_connection()
    row = conn.execute(
        "SELECT share_percentage FROM task_assignments WHERE task_id=? AND member_id=?",
        (task_id, member_id),
    ).fetchone()
    conn.close()
    if not row:
        return 0.0

    return round(task_score * (row["share_percentage"] / 100.0), 4)


def get_assessment_data(member_id, start_date, end_date):
    """
    Return all tasks assigned to a member in date range, with scores and delays.
    Filters by task issue_date (when work started) rather than created_at.
    """
    conn = get_connection()
    rows = conn.execute("""
        SELECT t.*, p.name AS project_name,
               ta.share_percentage
        FROM task_assignments ta
        JOIN tasks t ON t.id = ta.task_id
        LEFT JOIN projects p ON p.id = t.project_id
        WHERE ta.member_id = ?
          AND t.issue_date >= ?
          AND t.issue_date <= ?
        ORDER BY t.issue_date DESC
    """, (member_id, start_date, end_date)).fetchall()
    conn.close()

    results = []
    for r in rows:
        r = dict(r)
        task_score = compute_task_score(r["id"])
        person_contrib = round(task_score * (r["share_percentage"] / 100.0), 4) if task_score else 0

        # Phase info
        phases = get_task_phases(r["id"])

        # Delay info
        total_delay = 0
        completed_count = 0
        for p in phases:
            if p["completion_date"] and p["deadline_date"]:
                try:
                    comp = datetime.strptime(p["completion_date"], "%Y-%m-%d").date()
                    dead = datetime.strptime(p["deadline_date"], "%Y-%m-%d").date()
                    delay = (comp - dead).days
                    if delay > 0:
                        total_delay += delay
                    completed_count += 1
                except ValueError:
                    pass

        results.append({
            "task_id": r["id"],
            "title": r["title"],
            "project": r["project_name"],
            "status": r["status"],
            "severity": r["severity"],
            "importance": r["importance"],
            "share": r["share_percentage"],
            "task_score": task_score,
            "person_score": person_contrib,
            "phases_completed": completed_count,
            "phases_total": len(phases),
            "total_delay_days": total_delay,
            "completion_date": r.get("completed_at", ""),
        })
    return results


def get_task_phases(task_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM task_phases WHERE task_id = ? ORDER BY phase_number", (task_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_person_scores(date_ref=None):
    """
    Compute aggregate score for each person for tasks active in the given period.
    date_ref = 'YYYY-MM-DD' or None (today).
    """
    if date_ref is None:
        date_ref = datetime.now().strftime("%Y-%m-%d")

    # Use a 90-day window back from date_ref
    from datetime import timedelta
    ref_dt = datetime.strptime(date_ref, "%Y-%m-%d")
    start = (ref_dt - timedelta(days=90)).strftime("%Y-%m-%d")
    end = date_ref

    members = get_team_members()
    results = []
    for m in members:
        data = get_assessment_data(m["id"], start, end)
        total_score = sum(item["person_score"] for item in data if item["person_score"])
        completed = sum(1 for d in data if d["status"] == "done")
        delayed = sum(1 for d in data if d["total_delay_days"] > 0)
        results.append({
            "member_id": m["id"],
            "name": m["name"],
            "role": m["role"],
            "total_score": round(total_score, 4),
            "tasks_total": len(data),
            "tasks_completed": completed,
            "tasks_delayed": delayed,
        })

    # Sort by total_score descending
    results.sort(key=lambda x: x["total_score"], reverse=True)
    return results


# ── Stats / Charts ────────────────────────────────────────────────────

def tasks_by_status():
    conn = get_connection()
    rows = conn.execute(
        "SELECT status, COUNT(*) as count FROM tasks GROUP BY status"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def tasks_by_priority():
    conn = get_connection()
    rows = conn.execute(
        "SELECT priority, COUNT(*) as count FROM tasks GROUP BY priority"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def tasks_by_source():
    conn = get_connection()
    rows = conn.execute(
        "SELECT source, COUNT(*) as count FROM tasks WHERE source != '' GROUP BY source"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def tasks_per_member():
    conn = get_connection()
    rows = conn.execute("""
        SELECT m.name, COUNT(ta.task_id) as count
        FROM team_members m
        LEFT JOIN task_assignments ta ON ta.member_id = m.id
        GROUP BY m.id
        ORDER BY count DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def severity_importance_grid():
    """Return avg score per (severity, importance) combo."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT severity, importance, COUNT(*) as count
        FROM tasks
        GROUP BY severity, importance
        ORDER BY severity, importance
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]