"""Seed the C&EM Task Board database with realistic sample data."""
from database import (
    init_db, add_team_member, add_project, add_task,
    set_task_assignments, set_task_phases,
)
from datetime import datetime, timedelta
import random

init_db()

# ── Team Members ──────────────────────────────────
members_data = [
    ("Alice Chen",    "Team Lead",       "alice@cem.com",    "+1-555-0101"),
    ("Bob Martinez",  "Senior Developer","bob@cem.com",      "+1-555-0102"),
    ("Carol Singh",   "Backend Dev",     "carol@cem.com",    "+1-555-0103"),
    ("Dave Kim",      "QA Engineer",     "dave@cem.com",     "+1-555-0104"),
    ("Eve Johnson",   "Designer",        "eve@cem.com",      "+1-555-0105"),
    ("Frank Liu",     "DevOps Engineer", "frank@cem.com",    "+1-555-0106"),
]
member_ids = []
for name, role, email, phone in members_data:
    mid = add_team_member(name, role, email, phone)
    member_ids.append(mid)

# ── Projects ──────────────────────────────────────
projects = [
    ("Website Redesign", "Complete overhaul of company website UI/UX", "active"),
    ("Mobile App v2",    "Version 2 of mobile application with new features", "active"),
    ("Analytics Engine", "Real-time data analytics pipeline", "active"),
    ("Legacy Migration", "Migrate legacy monolith to microservices architecture", "on_hold"),
]
project_ids = []
for name, desc, status in projects:
    pid = add_project(name, desc, status)
    project_ids.append(pid)

# ── Helper: date offsets ──────────────────────────
def d(offset):
    """Return YYYY-MM-DD for days offset from today."""
    return (datetime.now() + timedelta(days=offset)).strftime("%Y-%m-%d")

# ── Tasks ─────────────────────────────────────────
# (title, desc, source, order, issue, sev, imp, prio, status, proj_idx, created_by_idx, deadline, phases, assignments)
# assignments: [(member_idx, share%), ...]
# phases: [(phase_num, deadline, completion, score), ...]

task_specs = [
    # ── Website Redesign (proj 0) ────────────────
    {
        "title": "Design homepage mockup",
        "desc": "Create Figma mockups for new responsive homepage with hero section, features grid, and testimonials",
        "source": "Product Team",
        "order": "WR-001",
        "issue": d(-20),
        "sev": 4, "imp": 5,
        "prio": "urgent",
        "status": "review",
        "proj": 0, "creator": 0,
        "deadline": d(5),
        "assignments": [(4, 60), (0, 40)],  # Eve 60%, Alice 40%
        "phases": [
            (1, d(-5), d(-10), 85),
            (2, d(2), None, None),
        ],
    },
    {
        "title": "Build responsive navbar",
        "desc": "Implement collapsible navbar with mobile hamburger menu, dark mode toggle, and dropdowns",
        "source": "UI/UX Review",
        "order": "WR-002",
        "issue": d(-15),
        "sev": 3, "imp": 4,
        "prio": "high",
        "status": "in_progress",
        "proj": 0, "creator": 0,
        "deadline": d(10),
        "assignments": [(1, 100)],  # Bob 100%
        "phases": [
            (1, d(0), d(-5), 78),
            (2, d(5), None, None),
            (3, d(10), None, None),
        ],
    },
    {
        "title": "Set up CI/CD pipeline",
        "desc": "Configure GitHub Actions for automated testing, linting, and deployment to staging",
        "source": "DevOps Sync",
        "order": "WR-003",
        "issue": d(-10),
        "sev": 2, "imp": 3,
        "prio": "medium",
        "status": "todo",
        "proj": 0, "creator": 0,
        "deadline": d(15),
        "assignments": [(5, 100)],  # Frank 100%
        "phases": [
            (1, d(5), None, None),
            (2, d(15), None, None),
        ],
    },
    {
        "title": "Implement contact form",
        "desc": "Server-side validation, CAPTCHA, email notification via SendGrid",
        "source": "Customer Feedback",
        "order": "WR-004",
        "issue": d(-8),
        "sev": 2, "imp": 2,
        "prio": "low",
        "status": "on_hold",
        "proj": 0, "creator": 0,
        "deadline": d(20),
        "assignments": [(2, 100)],  # Carol 100%
        "phases": [
            (1, d(10), None, None),
        ],
    },
    # ── Mobile App v2 (proj 1) ───────────────────
    {
        "title": "User authentication flow",
        "desc": "OAuth2 login with Google, Apple, and email/password with biometric support",
        "source": "Security Audit",
        "order": "MA-001",
        "issue": d(-25),
        "sev": 5, "imp": 5,
        "prio": "urgent",
        "status": "in_progress",
        "proj": 1, "creator": 0,
        "deadline": d(3),
        "assignments": [(2, 60), (1, 40)],  # Carol 60%, Bob 40%
        "phases": [
            (1, d(-10), d(-15), 92),
            (2, d(-2), None, None),
            (3, d(3), None, None),
        ],
    },
    {
        "title": "Push notifications",
        "desc": "Integrate FCM (Android) and APNs (iOS) with in-app notification center",
        "source": "Product Team",
        "order": "MA-002",
        "issue": d(-12),
        "sev": 4, "imp": 4,
        "prio": "high",
        "status": "todo",
        "proj": 1, "creator": 0,
        "deadline": d(14),
        "assignments": [(2, 100)],  # Carol 100%
        "phases": [
            (1, d(5), None, None),
            (2, d(14), None, None),
        ],
    },
    {
        "title": "Offline mode support",
        "desc": "Cache API responses using SQLite on device with sync queue for reconnection",
        "source": "Architecture Review",
        "order": "MA-003",
        "issue": d(-14),
        "sev": 3, "imp": 4,
        "prio": "medium",
        "status": "review",
        "proj": 1, "creator": 0,
        "deadline": d(7),
        "assignments": [(1, 70), (2, 30)],  # Bob 70%, Carol 30%
        "phases": [
            (1, d(-5), d(-8), 88),
            (2, d(2), d(0), 95),
        ],
    },
    {
        "title": "UI Polish pass",
        "desc": "Refine spacing, typography, animations, and dark mode consistency",
        "source": "QA Report",
        "order": "MA-004",
        "issue": d(-6),
        "sev": 2, "imp": 3,
        "prio": "medium",
        "status": "todo",
        "proj": 1, "creator": 0,
        "deadline": d(12),
        "assignments": [(4, 100)],  # Eve 100%
        "phases": [
            (1, d(5), None, None),
            (2, d(12), None, None),
        ],
    },
    {
        "title": "Beta testing coordination",
        "desc": "Manage TestFlight and Play Console beta rollout with feedback pipeline",
        "source": "Management",
        "order": "MA-005",
        "issue": d(-4),
        "sev": 3, "imp": 2,
        "prio": "high",
        "status": "todo",
        "proj": 1, "creator": 0,
        "deadline": d(18),
        "assignments": [(3, 100)],  # Dave 100%
        "phases": [
            (1, d(8), None, None),
            (2, d(18), None, None),
        ],
    },
    # ── Analytics Engine (proj 2) ─────────────────
    {
        "title": "Design data schema",
        "desc": "Define dimensional model for event data — facts, dimensions, and aggregations",
        "source": "Architecture Review",
        "order": "AE-001",
        "issue": d(-40),
        "sev": 4, "imp": 5,
        "prio": "high",
        "status": "done",
        "proj": 2, "creator": 0,
        "deadline": d(-30),
        "assignments": [(0, 100)],  # Alice 100%
        "phases": [
            (1, d(-35), d(-38), 96),
            (2, d(-30), d(-32), 90),
        ],
    },
    {
        "title": "Kafka stream ingestion",
        "desc": "Build consumer group for real-time event processing with exactly-once semantics",
        "source": "Tech Stack Decision",
        "order": "AE-002",
        "issue": d(-30),
        "sev": 5, "imp": 5,
        "prio": "urgent",
        "status": "in_progress",
        "proj": 2, "creator": 0,
        "deadline": d(5),
        "assignments": [(5, 80), (2, 20)],  # Frank 80%, Carol 20%
        "phases": [
            (1, d(-15), d(-18), 82),
            (2, d(-5), d(-3), 75),
            (3, d(5), None, None),
        ],
    },
    {
        "title": "Dashboard API endpoints",
        "desc": "REST endpoints serving aggregated chart data with configurable time windows",
        "source": "Product Team",
        "order": "AE-003",
        "issue": d(-18),
        "sev": 3, "imp": 4,
        "prio": "high",
        "status": "todo",
        "proj": 2, "creator": 0,
        "deadline": d(12),
        "assignments": [(2, 70), (5, 30)],  # Carol 70%, Frank 30%
        "phases": [
            (1, d(2), None, None),
            (2, d(12), None, None),
        ],
    },
    {
        "title": "Alerting rules engine",
        "desc": "Configurable threshold-based alerting with Slack/email/webhook integrations",
        "source": "Customer Request",
        "order": "AE-004",
        "issue": d(-10),
        "sev": 3, "imp": 3,
        "prio": "medium",
        "status": "on_hold",
        "proj": 2, "creator": 0,
        "deadline": d(25),
        "assignments": [(5, 100)],  # Frank 100%
        "phases": [
            (1, d(10), None, None),
            (2, d(25), None, None),
        ],
    },
    # ── Legacy Migration (proj 3 — on hold) ──────
    {
        "title": "Database schema migration plan",
        "desc": "Design and document the DB migration strategy with rollback procedures",
        "source": "Architecture Review",
        "order": "LM-001",
        "issue": d(-50),
        "sev": 4, "imp": 4,
        "prio": "high",
        "status": "done",
        "proj": 3, "creator": 0,
        "deadline": d(-45),
        "assignments": [(0, 60), (2, 40)],  # Alice 60%, Carol 40%
        "phases": [
            (1, d(-48), d(-50), 95),
            (2, d(-45), d(-46), 88),
        ],
    },
    {
        "title": "API gateway setup",
        "desc": "Configure Kong API gateway for service routing, rate limiting, and auth",
        "source": "Infra Team",
        "order": "LM-002",
        "issue": d(-35),
        "sev": 3, "imp": 3,
        "prio": "medium",
        "status": "cancel",
        "proj": 3, "creator": 0,
        "deadline": d(-20),
        "assignments": [(5, 100)],  # Frank 100%
        "phases": [
            (1, d(-30), None, None),
        ],
    },
]

for spec in task_specs:
    tid = add_task(
        title=spec["title"],
        description=spec["desc"],
        source=spec["source"],
        task_order=spec["order"],
        issue_date=spec["issue"],
        severity=spec["sev"],
        importance=spec["imp"],
        priority=spec["prio"],
        status=spec["status"],
        project_id=project_ids[spec["proj"]],
        created_by=member_ids[spec["creator"]],
        deadline=spec["deadline"],
    )

    # Assignments
    assign_data = [(member_ids[mi], share) for mi, share in spec["assignments"]]
    set_task_assignments(tid, assign_data)

    # Phases
    phase_data = []
    for pnum, pdead, pcomp, pscore in spec["phases"]:
        phase_data.append((pnum, pdead))
    set_task_phases(tid, phase_data)

    # Complete phases that have completion data
    from database import get_connection
    conn = get_connection()
    for pnum, pdead, pcomp, pscore in spec["phases"]:
        if pcomp is not None and pscore is not None:
            conn.execute(
                "UPDATE task_phases SET completion_date=?, score=? WHERE task_id=? AND phase_number=?",
                (pcomp, pscore, tid, pnum),
            )
    conn.commit()
    conn.close()

print("Database seeded successfully!")
print(f"  {len(members_data)} team members (with phone)")
print(f"  {len(projects)} projects")
print(f"  {len(task_specs)} tasks (with multi-assignee, phases, severity, importance)")
print(f"  Scoring formula: Sev × Imp × (avg_phase/100) × (2-days_delay/allowable) / 50")