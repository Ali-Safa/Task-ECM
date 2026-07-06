"""
C&EM Task Board — Streamlit App
Project management with scoring, phases, multi-assignee, and personal assessment.
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, date, timedelta

from database import (
    init_db, get_tasks, get_task_detail, add_task, update_task, delete_task,
    get_team_members, add_team_member, update_team_member, delete_team_member,
    get_projects, add_project, update_project, delete_project,
    set_task_assignments, set_task_phases, complete_phase,
    tasks_by_status, tasks_by_priority, tasks_by_source, tasks_per_member,
    compute_task_score, compute_person_score, get_assessment_data,
    get_all_person_scores, get_task_phases, severity_importance_grid,
)

st.set_page_config(page_title="C&EM Task Board", page_icon="📋", layout="wide")
init_db()

# ── Color maps ────────────────────────────────────
STATUS_COLORS = {
    "todo": "#6b7280", "in_progress": "#3b82f6", "review": "#f59e0b",
    "on_hold": "#8b5cf6", "cancel": "#ef4444", "done": "#22c55e",
}
PRIORITY_COLORS = {
    "low": "#9ca3af", "medium": "#3b82f6", "high": "#f97316", "urgent": "#ef4444",
}
STATUS_ORDER = ["todo", "in_progress", "review", "on_hold", "cancel", "done"]

# ── Sidebar ───────────────────────────────────────
st.sidebar.title("📋 C&EM Task Board")
page = st.sidebar.radio("Navigate", [
    "📊 Overview", "📝 Task Board", "👥 Team", "📈 Assessment", "⚙️ Settings"
], label_visibility="collapsed")
st.sidebar.divider()
with st.sidebar.expander("📖 Scoring Formula", expanded=False):
    st.markdown("""
    **Task Score =**  
    Severity(1‑5) × Importance(1‑5)  
    × (avg phase score / 100)  
    × (2 − delay_days / allowable_days)  
    ÷ 50

    **Person Score** = Task Score × (share / 100)
    """)

# ═══════════════════════════════════════════════════
# PAGE: Overview
# ═══════════════════════════════════════════════════
if page == "📊 Overview":
    st.title("📊 Overview")

    all_tasks = get_tasks()
    total = len(all_tasks)
    todo = sum(1 for t in all_tasks if t["status"] == "todo")
    ip = sum(1 for t in all_tasks if t["status"] == "in_progress")
    done = sum(1 for t in all_tasks if t["status"] == "done")
    hold = sum(1 for t in all_tasks if t["status"] == "on_hold")
    cancelled = sum(1 for t in all_tasks if t["status"] == "cancel")

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1: st.metric("Total", total)
    with col2: st.metric("To Do", todo)
    with col3: st.metric("In Progress", ip)
    with col4: st.metric("On Hold", hold)
    with col5: st.metric("Cancelled", cancelled)
    with col6: st.metric("Completed", done)

    st.divider()

    # ── Charts row ──
    col1, col2 = st.columns(2)
    with col1:
        data = tasks_by_status()
        if data:
            df = pd.DataFrame(data)
            fig = px.pie(df, names="status", values="count", title="Tasks by Status",
                         color="status", color_discrete_map=STATUS_COLORS, hole=0.4,
                         category_orders={"status": STATUS_ORDER})
            fig.update_traces(textposition="inside", textinfo="percent+label")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No tasks yet.")

        data = tasks_by_source()
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, x="source", y="count", title="Tasks by Source",
                         color="source", text_auto=True)
            fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Count")
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        data = tasks_by_priority()
        if data:
            df = pd.DataFrame(data)
            order = ["urgent", "high", "medium", "low"]
            fig = px.bar(df, x="priority", y="count", title="Tasks by Priority",
                         color="priority", color_discrete_map=PRIORITY_COLORS, text_auto=True,
                         category_orders={"priority": order})
            fig.update_layout(xaxis_title="", yaxis_title="Count")
            st.plotly_chart(fig, use_container_width=True)

        data = tasks_per_member()
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, y="name", x="count", title="Tasks per Member",
                         orientation="h", color="name", text_auto=True)
            fig.update_layout(showlegend=False, xaxis_title="Tasks", yaxis_title="",
                              yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # ── Person Scores Leaderboard ──
    st.subheader("🏆 Person Scores")
    ref_date = st.date_input("Reference date", value=date.today(), key="overview_date")
    scores = get_all_person_scores(ref_date.isoformat())

    if scores:
        cols = st.columns(len(scores))
        for i, s in enumerate(scores):
            with cols[i]:
                with st.container(border=True):
                    st.metric(f"👤 {s['name']}", f"{s['total_score']:.2f}")
                    st.caption(f"{s['role']}")
                    st.markdown(f"Tasks: {s['tasks_total']} · ✅ {s['tasks_completed']} · ⚠️ {s['tasks_delayed']} delayed")

        df = pd.DataFrame(scores)
        fig = px.bar(df, x="name", y="total_score", title="Score Comparison",
                     color="name", text_auto=".2f", color_discrete_sequence=px.colors.qualitative.Bold)
        fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Score")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No scored data for this period.")


# ═══════════════════════════════════════════════════
# PAGE: Task Board
# ═══════════════════════════════════════════════════
elif page == "📝 Task Board":
    st.title("📝 Task Board")

    members = get_team_members()
    projects = get_projects()
    member_opts = {m["id"]: m["name"] for m in members}
    proj_opts = {p["id"]: p["name"] for p in projects}

    # ── Filters ──
    with st.expander("🔍 Filters", expanded=True):
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            sf = st.selectbox("Status", ["all"] + [s.replace("_", " ").title() for s in STATUS_ORDER],
                              format_func=lambda x: x.title())
            status_filter = sf.lower().replace(" ", "_") if sf != "All" else "all"
        with col2:
            pf = st.selectbox("Priority", ["all", "low", "medium", "high", "urgent"],
                              format_func=lambda x: x.title())
            priority_filter = pf if pf != "all" else "all"
        with col3:
            # Source filter
            srcs = set()
            for t in get_tasks():
                if t.get("source"):
                    srcs.add(t["source"])
            src_opts = ["all"] + sorted(srcs)
            source_filter = st.selectbox("Source", src_opts, format_func=lambda x: x.title())
        with col4:
            search_term = st.text_input("🔎 Search", placeholder="Title / desc / source...")

    filters = {}
    if status_filter != "all": filters["status"] = status_filter
    if priority_filter != "all": filters["priority"] = priority_filter
    if source_filter != "all": filters["source"] = source_filter
    if search_term: filters["search"] = search_term

    tasks = get_tasks(filters if filters else None)

    # ── Add Task ──
    with st.popover("➕ Add Task", use_container_width=False):
        with st.form("add_task"):
            col1, col2 = st.columns(2)
            with col1:
                title = st.text_input("Title*")
                source = st.text_input("Source", placeholder="e.g. Product Team, Security Audit")
                task_order = st.text_input("Task Order #", placeholder="e.g. WR-001")
                issue_date = st.date_input("Issue Date", value=None)
                deadline = st.date_input("Deadline", value=None)
            with col2:
                sev = st.slider("Severity (1-5)", 1, 5, 3)
                imp = st.slider("Importance (1-5)", 1, 5, 3)
                prio = st.selectbox("Priority", ["low", "medium", "high", "urgent"],
                                    format_func=lambda x: x.title())
                status = st.selectbox("Status", STATUS_ORDER,
                                      format_func=lambda x: x.replace("_", " ").title())
                proj = st.selectbox("Project", options=[None] + [p["id"] for p in projects],
                                    format_func=lambda x: "— None —" if x is None else proj_opts.get(x, ""))
            desc = st.text_area("Description", height=80)

            st.subheader("👥 Assignees & Share %")
            assign_cols = st.columns(2)
            assignees = []
            for i, m in enumerate(members):
                with assign_cols[i % 2]:
                    checked = st.checkbox(m["name"], key=f"add_assign_{m['id']}")
                    if checked:
                        share = st.number_input(f"{m['name']} share %", 1, 100, 100,
                                                 key=f"add_share_{m['id']}")
                        assignees.append((m["id"], share))

            st.subheader("📅 Phases (1-3 deadlines)")
            num_phases = st.selectbox("Number of phases", [1, 2, 3], index=0)
            phase_deadlines = []
            for i in range(num_phases):
                pd_val = st.date_input(f"Phase {i+1} deadline", value=None,
                                        key=f"add_phase_{i}")
                phase_deadlines.append((i+1, pd_val))

            if st.form_submit_button("Create Task", type="primary"):
                if title.strip():
                    # Validate share percentages sum to 100%
                    if assignees:
                        total_share = sum(share for _, share in assignees)
                        if total_share != 100:
                            st.error(f"Share percentages must sum to 100% (currently {total_share}%)")
                            st.stop()

                    due_str = deadline.isoformat() if deadline else None
                    issue_str = issue_date.isoformat() if issue_date else None
                    tid = add_task(title.strip(), desc.strip(), source.strip(),
                                    task_order.strip(), issue_str, sev, imp,
                                    prio, status, proj if proj else None,
                                    None, due_str)
                    if assignees:
                        set_task_assignments(tid, assignees)
                    valid_phases = [(n, d.isoformat()) for n, d in phase_deadlines if d]
                    if valid_phases:
                        set_task_phases(tid, valid_phases)
                    st.success("Task created!")
                    st.rerun()
                else:
                    st.error("Title is required.")

    # ── Task Table ──
    if tasks:
        df = pd.DataFrame(tasks)
        for c in ["issue_date", "deadline"]:
            df[c] = pd.to_datetime(df[c], errors="coerce").dt.date
        df["created_at"] = pd.to_datetime(df["created_at"]).dt.strftime("%Y-%m-%d")

        display = df[["id", "title", "source", "task_order", "status", "priority",
                       "severity", "importance", "assignees_str", "project_name",
                       "issue_date", "deadline", "created_at"]].rename(columns={
            "id": "ID", "title": "Title", "source": "Source", "task_order": "Order",
            "status": "Status", "priority": "Priority", "severity": "Sev", "importance": "Imp",
            "assignees_str": "Assignees", "project_name": "Project",
            "issue_date": "Issued", "deadline": "Deadline", "created_at": "Created",
        })

        def badge_css(val, cmap):
            c = cmap.get(val, "#999")
            return f"background-color: {c}; color: white; border-radius: 8px; padding: 2px 8px;"

        styled = display.style.map(lambda v: badge_css(v, STATUS_COLORS), subset=["Status"]) \
                               .map(lambda v: badge_css(v, PRIORITY_COLORS), subset=["Priority"])
        st.dataframe(styled, use_container_width=True, height=450, hide_index=True)

        # ── Edit / Delete ──
        st.divider()
        st.subheader("✏️ Edit / Complete Phases / Delete")
        task_sel = st.selectbox("Select task", display["ID"].tolist(),
                                format_func=lambda x: f"#{x} — {display[display['ID']==x]['Title'].values[0][:60]}")

        detail = get_task_detail(task_sel)
        if detail:
            with st.form("edit_task"):
                col1, col2 = st.columns(2)
                with col1:
                    t_title = st.text_input("Title", value=detail["title"])
                    t_source = st.text_input("Source", value=detail.get("source", ""))
                    t_order = st.text_input("Task Order", value=detail.get("task_order", ""))
                    issue_val = pd.to_datetime(detail.get("issue_date"), errors="coerce")
                    t_issue = st.date_input("Issue Date", value=issue_val.date() if not pd.isna(issue_val) else None)
                    dl_val = pd.to_datetime(detail.get("deadline"), errors="coerce")
                    t_deadline = st.date_input("Deadline", value=dl_val.date() if not pd.isna(dl_val) else None)
                with col2:
                    t_sev = st.slider("Severity", 1, 5, detail.get("severity", 3))
                    t_imp = st.slider("Importance", 1, 5, detail.get("importance", 3))
                    t_prio = st.selectbox("Priority", ["low", "medium", "high", "urgent"],
                                          index=["low", "medium", "high", "urgent"].index(detail["priority"]),
                                          format_func=lambda x: x.title())
                    t_status = st.selectbox("Status", STATUS_ORDER,
                                            index=STATUS_ORDER.index(detail["status"]),
                                            format_func=lambda x: x.replace("_", " ").title())
                    t_proj = st.selectbox("Project", options=[None] + [p["id"] for p in projects],
                                          format_func=lambda x: "— None —" if x is None else proj_opts.get(x, ""),
                                          index=([None] + [p["id"] for p in projects]).index(detail["project_id"]) if detail["project_id"] else 0)
                t_desc = st.text_area("Description", value=detail.get("description", ""), height=60)

                st.subheader("👥 Assignees")
                existing_assign = {(a["member_id"], a["share_percentage"]) for a in detail.get("assignments", [])}
                assign_cols = st.columns(2)
                new_assign = []
                for i, m in enumerate(members):
                    with assign_cols[i % 2]:
                        was_checked = m["id"] in [a["member_id"] for a in detail.get("assignments", [])]
                        checked = st.checkbox(m["name"], value=was_checked, key=f"eassign_{m['id']}")
                        old_share = next((a["share_percentage"] for a in detail.get("assignments", []) if a["member_id"] == m["id"]), 100)
                        if checked:
                            share = st.number_input(f"{m['name']} share %", 1, 100, int(old_share),
                                                     key=f"eshare_{m['id']}")
                            new_assign.append((m["id"], share))

                st.subheader("📅 Phases")
                phases = detail.get("phases", [])
                new_phases = []
                for i, p in enumerate(phases):
                    st.markdown(f"**Phase {p['phase_number']}**")
                    col1, col2, col3 = st.columns(3)
                    pdead = pd.to_datetime(p["deadline_date"], errors="coerce")
                    with col1:
                        new_dl = st.date_input(f"Deadline", value=pdead.date() if not pd.isna(pdead) else None,
                                                key=f"epdead_{p['id']}")
                    with col2:
                        pcomp = pd.to_datetime(p.get("completion_date"), errors="coerce") if p.get("completion_date") else None
                        comp_date = st.date_input("Completion date",
                                                   value=pcomp.date() if pcomp is not None and not pd.isna(pcomp) else None,
                                                   key=f"ecomp_{p['id']}")
                    with col3:
                        pscore = p.get("score") if p.get("score") else 0
                        score = st.number_input("Score (0-100)", 0, 100, int(pscore) if pscore else 0,
                                                 key=f"escore_{p['id']}")
                    new_phases.append((p["phase_number"], new_dl, comp_date, score))

                # If fewer phases than max, allow adding
                if len(phases) < 3:
                    extra = st.number_input("Add phase #", min_value=len(phases)+1, max_value=3,
                                             value=len(phases)+1, step=1)
                    extra_dl = st.date_input(f"Phase {extra} deadline", value=None, key="extra_dl")
                    if extra_dl:
                        new_phases.append((extra, extra_dl, None, 0))

                save_col, del_col = st.columns(2)
                with save_col:
                    if st.form_submit_button("💾 Save Changes", type="primary"):
                        if t_title.strip():
                            # Validate share percentages sum to 100%
                            if new_assign:
                                total_share = sum(share for _, share in new_assign)
                                if total_share != 100:
                                    st.error(f"Share percentages must sum to 100% (currently {total_share}%)")
                                    st.stop()

                            update_task(task_sel, t_title.strip(), t_desc.strip(),
                                        t_source.strip(), t_order.strip(),
                                        t_issue.isoformat() if t_issue else None,
                                        t_sev, t_imp, t_prio, t_status,
                                        t_proj if t_proj else None,
                                        t_deadline.isoformat() if t_deadline else None)
                            if new_assign:
                                set_task_assignments(task_sel, new_assign)
                            phase_records = [(n, dl.isoformat(), comp.isoformat() if comp else None, sc)
                                             for n, dl, comp, sc in new_phases if dl]
                            # Save phases (delete & re-insert)
                            from database import get_connection
                            conn = get_connection()
                            conn.execute("DELETE FROM task_phases WHERE task_id = ?", (task_sel,))
                            for n, dl_iso, comp_iso, sc in phase_records:
                                conn.execute(
                                    "INSERT INTO task_phases (task_id, phase_number, deadline_date, completion_date, score) VALUES (?,?,?,?,?)",
                                    (task_sel, n, dl_iso, comp_iso, sc if sc > 0 else None),
                                )
                            conn.commit()
                            conn.close()
                            st.success("Task saved!")
                            st.rerun()
                with del_col:
                    if st.form_submit_button("🗑️ Delete Task"):
                        delete_task(task_sel)
                        st.warning("Deleted.")
                        st.rerun()
    else:
        st.info("No tasks match filters.")


# ═══════════════════════════════════════════════════
# PAGE: Team
# ═══════════════════════════════════════════════════
elif page == "👥 Team":
    st.title("👥 Team Members")

    with st.expander("➕ Add Member", expanded=False):
        with st.form("add_member"):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("Name*")
                role = st.text_input("Role")
            with col2:
                email = st.text_input("Email*")
                phone = st.text_input("Phone")
            if st.form_submit_button("Add", type="primary"):
                if name.strip() and email.strip():
                    try:
                        add_team_member(name.strip(), role.strip(), email.strip(), phone.strip())
                        st.success(f"Added {name}!")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
                else:
                    st.error("Name & email required.")

    members = get_team_members()
    if members:
        cols = st.columns(3)
        for i, m in enumerate(members):
            with cols[i % 3]:
                with st.container(border=True):
                    st.subheader(f"👤 {m['name']}")
                    st.caption(f"**{m['role']}**")
                    st.markdown(f"📧 {m['email']}  \n📞 {m.get('phone', '—')}")

                    with st.expander("✏️ Edit / Delete"):
                        with st.form(f"edit_member_{m['id']}"):
                            ename = st.text_input("Name", value=m["name"], key=f"en_{m['id']}")
                            erole = st.text_input("Role", value=m["role"], key=f"er_{m['id']}")
                            eemail = st.text_input("Email", value=m["email"], key=f"ee_{m['id']}")
                            ephone = st.text_input("Phone", value=m.get("phone", ""), key=f"eph_{m['id']}")
                            c1, c2 = st.columns(2)
                            with c1:
                                if st.form_submit_button("💾 Save"):
                                    update_team_member(m["id"], ename.strip(), erole.strip(), eemail.strip(), ephone.strip())
                                    st.rerun()
                            with c2:
                                if st.form_submit_button("🗑️ Remove"):
                                    delete_team_member(m["id"])
                                    st.rerun()
    else:
        st.info("No members yet.")


# ═══════════════════════════════════════════════════
# PAGE: Assessment
# ═══════════════════════════════════════════════════
elif page == "📈 Assessment":
    st.title("📈 Personal Assessment")
    st.caption("View and evaluate each team member's performance over a selected period.")

    members = get_team_members()
    if not members:
        st.warning("Add team members first.")
        st.stop()

    member_lookup = {m["id"]: m["name"] for m in members}
    sel_member = st.selectbox("Select Team Member", members,
                               format_func=lambda m: f"{m['name']} — {m['role']}")

    col1, col2 = st.columns(2)
    with col1:
        start = st.date_input("From", value=date.today() - timedelta(days=90))
    with col2:
        end = st.date_input("To", value=date.today())

    data = get_assessment_data(sel_member["id"], start.isoformat(), end.isoformat())

    st.divider()
    if data:
        total_score = sum(d["person_score"] for d in data)
        total_delays = sum(d["total_delay_days"] for d in data)
        completed = sum(1 for d in data if d["status"] == "done")

        col1, col2, col3, col4 = st.columns(4)
        with col1: st.metric("Total Score", f"{total_score:.2f}")
        with col2: st.metric("Tasks", len(data))
        with col3: st.metric("Completed", completed)
        with col4: st.metric("Total Delays (days)", total_delays)

        # Detail table
        tbl = pd.DataFrame(data)
        tbl["person_score"] = tbl["person_score"].apply(lambda x: f"{x:.4f}" if x else "—")
        tbl["task_score"] = tbl["task_score"].apply(lambda x: f"{x:.4f}" if x else "—")
        tbl["status"] = tbl["status"].apply(lambda x: x.replace("_", " ").title())

        display_tbl = tbl[["task_id", "title", "project", "status", "severity",
                           "importance", "share", "task_score", "person_score",
                           "phases_completed", "phases_total", "total_delay_days"]].rename(columns={
            "task_id": "ID", "title": "Task", "project": "Project", "status": "Status",
            "severity": "Sev", "importance": "Imp", "share": "Share%",
            "task_score": "Task Score", "person_score": "Person Score",
            "phases_completed": "Phases Done", "phases_total": "Total Phases",
            "total_delay_days": "Delay Days",
        })
        st.dataframe(display_tbl, use_container_width=True, hide_index=True)

        # Score breakdown chart
        st.subheader("Score Breakdown per Task")
        fig = px.bar(tbl, x="task_id", y="person_score", title=f"{sel_member['name']} — Score per Task",
                     color="status", text_auto=True, color_discrete_map=STATUS_COLORS)
        fig.update_layout(xaxis_title="Task ID", yaxis_title="Person Score")
        st.plotly_chart(fig, use_container_width=True)

        # Delay analysis
        delayed_tasks = [d for d in data if d["total_delay_days"] > 0]
        if delayed_tasks:
            st.subheader("⚠️ Delayed Tasks")
            delay_df = pd.DataFrame(delayed_tasks)
            st.dataframe(delay_df[["task_id", "title", "total_delay_days", "phases_completed", "phases_total"]].rename(
                columns={"task_id": "ID", "title": "Task", "total_delay_days": "Delay Days",
                         "phases_completed": "Phases Done", "phases_total": "Total Phases"}
            ), use_container_width=True, hide_index=True)
    else:
        st.info("No tasks found for this member in the selected period.")


# ═══════════════════════════════════════════════════
# PAGE: Settings
# ═══════════════════════════════════════════════════
elif page == "⚙️ Settings":
    st.title("⚙️ Settings — Projects")

    projects = get_projects()
    if projects:
        df = pd.DataFrame(projects)
        st.dataframe(df[["name", "status", "description"]].rename(
            columns={"name": "Name", "status": "Status", "description": "Description"}
        ), use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("✏️ Edit / Delete Project")
        proj_sel = st.selectbox("Select project", projects,
                                format_func=lambda p: f"{p['name']} ({p['status']})")
        with st.form("edit_project"):
            pname = st.text_input("Name", value=proj_sel["name"])
            pdesc = st.text_area("Description", value=proj_sel.get("description", ""))
            pstatus = st.selectbox("Status", ["active", "on_hold", "completed", "archived"],
                                   index=["active", "on_hold", "completed", "archived"].index(proj_sel["status"]))
            c1, c2 = st.columns(2)
            with c1:
                if st.form_submit_button("💾 Save"):
                    update_project(proj_sel["id"], pname.strip(), pdesc.strip(), pstatus)
                    st.rerun()
            with c2:
                if st.form_submit_button("🗑️ Delete"):
                    delete_project(proj_sel["id"])
                    st.rerun()
    else:
        st.info("No projects yet.")

    with st.expander("➕ Add Project"):
        with st.form("add_project"):
            pname = st.text_input("Name*")
            pdesc = st.text_area("Description")
            pstatus = st.selectbox("Status", ["active", "on_hold", "completed", "archived"])
            if st.form_submit_button("Create", type="primary"):
                if pname.strip():
                    add_project(pname.strip(), pdesc.strip(), pstatus)
                    st.success(f"Created '{pname}'!")
                    st.rerun()
                else:
                    st.error("Name required.")

    st.divider()
    st.subheader("🗄️ Data")
    if st.button("🔄 Reset & Re-seed DB"):
        from pathlib import Path
        import os, subprocess
        db = Path(__file__).parent / "project.db"
        if db.exists():
            os.remove(str(db))
        init_db()
        subprocess.run(["python", str(Path(__file__).parent / "seed_data.py")], capture_output=True)
        st.success("Reset & re-seeded!")
        st.rerun()