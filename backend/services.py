"""
CampusFlow business logic.

Everything that matters (statuses, rewards, reminders, leaderboard rules,
permissions on data) lives here. The API routers are thin wrappers, and these
functions only need a pymongo-style `db` object, so they are easy to test.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

UTC = timezone.utc

POINTS = {"on_time": 10, "early_bonus": 5, "distinction": 30, "topper": 50, "perfect_attendance": 20}
LOW_ATTENDANCE = 75.0
DISTINCTION_PERCENT = 75.0

# key -> (title, icon, description, bonus points)
BADGES = {
    "first_step": ("First Step", "🚀", "Your first on-time submission", 5),
    "hat_trick": ("Hat-trick", "🎯", "3 assignments submitted on time", 15),
    "punctual_pro": ("Punctual Pro", "⏱️", "10 assignments submitted on time", 50),
    "early_bird": ("Early Bird", "🐦", "Submitted more than 24 hours before the deadline", 5),
}


class ServiceError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


# ----------------------------------------------------------------- helpers
def new_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def clean(obj: Any) -> Any:
    """Make Mongo documents JSON-friendly: _id -> id, datetimes -> ISO strings."""
    if isinstance(obj, list):
        return [clean(o) for o in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "password_hash":
                continue
            out["id" if k == "_id" else k] = clean(v)
        return out
    if isinstance(obj, datetime):
        return as_utc(obj).isoformat().replace("+00:00", "Z")
    return obj


def _is_duplicate(exc: Exception) -> bool:
    return exc.__class__.__name__ == "DuplicateKeyError" or "duplicate key" in str(exc).lower()


def parse_day(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except Exception:
        raise ServiceError("Date must look like 2025-01-31")


def percent(part: float, whole: float) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def log_activity(db, actor: Optional[dict], action: str, detail: str = "") -> None:
    db.activity.insert_one({
        "_id": new_id(),
        "actor_id": actor["_id"] if actor else None,
        "actor_name": actor["name"] if actor else "System",
        "actor_role": actor["role"] if actor else "system",
        "action": action,
        "detail": detail,
        "created_at": utcnow(),
    })


def notify(db, user_id: str, title: str, message: str, kind: str = "info", key: Optional[str] = None) -> bool:
    """Create a notification. A `key` makes it idempotent (same key is sent once)."""
    if key and db.notifications.find_one({"user_id": user_id, "key": key}):
        return False
    doc = {"_id": new_id(), "user_id": user_id, "title": title, "message": message,
           "kind": kind, "read": False, "created_at": utcnow()}
    if key:
        doc["key"] = key
    try:
        db.notifications.insert_one(doc)
    except Exception as exc:  # pragma: no cover - race on unique index
        if _is_duplicate(exc):
            return False
        raise
    return True


def notify_many(db, user_ids: List[str], title: str, message: str, kind: str = "info") -> None:
    now = utcnow()
    docs = [{"_id": new_id(), "user_id": uid, "title": title, "message": message,
             "kind": kind, "read": False, "created_at": now} for uid in user_ids]
    if docs:
        db.notifications.insert_many(docs)


def students_in(db, semester: int) -> List[dict]:
    return list(db.users.find({"role": "student", "semester": semester, "active": True}).sort("name", 1))


def get_subject_for(db, user: dict, subject_id: str) -> dict:
    subject = db.subjects.find_one({"_id": subject_id})
    if not subject:
        raise ServiceError("Subject not found", 404)
    if user["role"] != "admin" and subject.get("teacher_id") != user["_id"]:
        raise ServiceError("You do not teach this subject", 403)
    return subject


# ---------------------------------------------------------- assignment state
def assignment_state(a: dict, sub: Optional[dict], now: datetime) -> str:
    """pending | overdue | submitted | late | missed  (computed, so it is always current)."""
    if sub:
        return "submitted" if sub.get("on_time") else "late"
    if a.get("status") == "closed":
        return "missed"
    return "overdue" if now > as_utc(a["due_at"]) else "pending"


def priority_of(a: dict, state: str, now: datetime) -> str:
    if state in ("submitted", "late", "missed"):
        return "done"
    left = as_utc(a["due_at"]) - now
    if left.total_seconds() < 0:
        return "urgent"
    if left < timedelta(hours=24):
        return "high"
    if left < timedelta(hours=72):
        return "medium"
    return "low"


def student_assignments(db, student: dict, now: Optional[datetime] = None) -> List[dict]:
    now = now or utcnow()
    subjects = {s["_id"]: s for s in db.subjects.find({"semester": student.get("semester")})}
    if not subjects:
        return []
    assigns = list(db.assignments.find({"subject_id": {"$in": list(subjects)}}).sort("due_at", 1))
    subs = {s["assignment_id"]: s for s in db.submissions.find({"student_id": student["_id"]})}
    out = []
    for a in assigns:
        sub = subs.get(a["_id"])
        state = assignment_state(a, sub, now)
        item = clean(a)
        item.update({
            "subject_name": subjects[a["subject_id"]]["name"],
            "state": state,
            "priority": priority_of(a, state, now),
            "submission": clean(sub) if sub else None,
            "graded": bool(sub and sub.get("status") == "graded"),
        })
        out.append(item)
    return out


# ------------------------------------------------------------------ rewards
def award(db, student_id: str, key: str, kind: str, title: str, points: int, icon: str,
          description: str = "") -> Optional[dict]:
    if db.rewards.find_one({"student_id": student_id, "key": key}):
        return None
    doc = {"_id": new_id(), "student_id": student_id, "key": key, "kind": kind, "title": title,
           "points": points, "icon": icon, "description": description, "seen": False,
           "created_at": utcnow()}
    try:
        db.rewards.insert_one(doc)
    except Exception as exc:  # pragma: no cover
        if _is_duplicate(exc):
            return None
        raise
    if points:
        db.users.update_one({"_id": student_id}, {"$inc": {"points": points}})
    return doc


def _award_badge(db, student_id: str, badge_key: str, extra_key: str = "") -> Optional[dict]:
    title, icon, desc, bonus = BADGES[badge_key]
    return award(db, student_id, "badge:" + badge_key + extra_key, "badge", title, bonus, icon, desc)


def _on_time_rewards(db, student: dict, a: dict, now: datetime) -> List[dict]:
    sid = student["_id"]
    early = (as_utc(a["due_at"]) - now) >= timedelta(hours=24)
    pts = POINTS["on_time"] + (POINTS["early_bonus"] if early else 0)
    got = [award(db, sid, "pts:" + a["_id"], "points", "On time: " + a["title"], pts, "⭐",
                 "Submitted before the deadline" + (" and more than 24 hours early" if early else ""))]
    count = db.submissions.count_documents({"student_id": sid, "on_time": True})
    for need, key in ((1, "first_step"), (3, "hat_trick"), (10, "punctual_pro")):
        if count >= need:
            got.append(_award_badge(db, sid, key))
    if early:
        got.append(_award_badge(db, sid, "early_bird"))
    # every assignment of this subject done on time -> subject badge
    subject_assigns = [x["_id"] for x in db.assignments.find({"subject_id": a["subject_id"]})]
    if len(subject_assigns) >= 2:
        done = db.submissions.count_documents(
            {"student_id": sid, "on_time": True, "assignment_id": {"$in": subject_assigns}})
        if done == len(subject_assigns):
            subj = db.subjects.find_one({"_id": a["subject_id"]}) or {"name": "subject"}
            got.append(award(db, sid, "badge:clear:" + a["subject_id"], "badge",
                             "Clean Sweep: " + subj["name"], 25, "🏅",
                             "Every assignment in this subject was handed in on time"))
    return [g for g in got if g]


def student_rewards(db, student: dict) -> dict:
    rows = list(db.rewards.find({"student_id": student["_id"]}).sort("created_at", -1))
    points = db.users.find_one({"_id": student["_id"]}).get("points", 0)
    return {
        "points": points,
        "level": 1 + points // 100,
        "level_progress": points % 100,
        "badges": clean([r for r in rows if r["kind"] == "badge"]),
        "history": clean(rows),
    }


def pop_unseen_rewards(db, student_id: str) -> List[dict]:
    rows = list(db.rewards.find({"student_id": student_id, "seen": False}).sort("created_at", 1))
    for r in rows:
        db.rewards.update_one({"_id": r["_id"]}, {"$set": {"seen": True}})
    return clean(rows)


# -------------------------------------------------------------- submissions
def submit_assignment(db, student: dict, assignment_id: str, text: str = "",
                      file_name: Optional[str] = None, file_id: Optional[str] = None,
                      now: Optional[datetime] = None) -> dict:
    now = now or utcnow()
    a = db.assignments.find_one({"_id": assignment_id})
    if not a:
        raise ServiceError("Assignment not found", 404)
    subject = db.subjects.find_one({"_id": a["subject_id"]})
    if not subject or subject["semester"] != student.get("semester"):
        raise ServiceError("This assignment is not assigned to you", 403)
    text = (text or "").strip()
    if not text and not file_id:
        raise ServiceError("Write an answer or attach a file before submitting")
    if a.get("status") == "closed":
        raise ServiceError("This assignment was closed by your teacher")

    attempt = {"text": text, "file_name": file_name, "file_id": file_id, "submitted_at": now}
    sub = db.submissions.find_one({"assignment_id": assignment_id, "student_id": student["_id"]})
    rewards: List[dict] = []
    if sub:
        if sub.get("status") == "graded":
            raise ServiceError("This submission is already graded, so it can no longer be changed")
        db.submissions.update_one({"_id": sub["_id"]}, {
            "$push": {"history": attempt},
            "$set": {"text": text, "file_name": file_name, "file_id": file_id, "updated_at": now}})
        action = "resubmitted"
    else:
        on_time = now <= as_utc(a["due_at"])
        sub = {"_id": new_id(), "assignment_id": assignment_id, "student_id": student["_id"],
               "subject_id": a["subject_id"], "text": text, "file_name": file_name, "file_id": file_id,
               "on_time": on_time, "status": "submitted", "marks": None, "feedback": "",
               "submitted_at": now, "updated_at": now, "history": [attempt]}
        db.submissions.insert_one(sub)
        if on_time:
            rewards = _on_time_rewards(db, student, a, now)
            for r in rewards:           # the response shows them, so they are "seen"
                db.rewards.update_one({"_id": r["_id"]}, {"$set": {"seen": True}})
        if subject.get("teacher_id"):
            notify(db, subject["teacher_id"], "New submission",
                   "%s submitted “%s”%s" % (student["name"], a["title"], "" if on_time else " (late)"),
                   "submission")
        action = "submitted"
    log_activity(db, student, "assignment_" + action, a["title"])
    fresh = db.submissions.find_one({"assignment_id": assignment_id, "student_id": student["_id"]})
    return {"submission": clean(fresh), "on_time": fresh["on_time"], "rewards": clean(rewards)}


def student_history(db, student: dict) -> List[dict]:
    """Every submission the student ever made, newest first."""
    subs = list(db.submissions.find({"student_id": student["_id"]}).sort("submitted_at", -1))
    a_map = {a["_id"]: a for a in db.assignments.find({"_id": {"$in": [s["assignment_id"] for s in subs]}})}
    s_map = {s["_id"]: s for s in db.subjects.find({})}
    out = []
    for s in subs:
        a = a_map.get(s["assignment_id"], {})
        item = clean(s)
        item["assignment_title"] = a.get("title", "(deleted assignment)")
        item["subject_name"] = s_map.get(s["subject_id"], {}).get("name", "")
        item["max_marks"] = a.get("max_marks")
        item["due_at"] = clean(a.get("due_at"))
        out.append(item)
    return out


# --------------------------------------------------------------- attendance
def attendance_summary(db, student: dict) -> List[dict]:
    subjects = list(db.subjects.find({"semester": student.get("semester")}).sort("name", 1))
    rows = list(db.attendance.find({"student_id": student["_id"]}))
    per: Dict[str, Dict[str, int]] = {}
    for r in rows:
        d = per.setdefault(r["subject_id"], {"total": 0, "present": 0})
        d["total"] += 1
        d["present"] += 1 if r["present"] else 0
    out = []
    for s in subjects:
        d = per.get(s["_id"], {"total": 0, "present": 0})
        out.append({"subject_id": s["_id"], "subject_name": s["name"], "total": d["total"],
                    "present": d["present"],
                    "percent": percent(d["present"], d["total"]) if d["total"] else None})
    return out


def attendance_sheet(db, user: dict, subject_id: str, day: str) -> dict:
    subject = get_subject_for(db, user, subject_id)
    day = parse_day(day)
    marked = {r["student_id"]: r["present"] for r in db.attendance.find({"subject_id": subject_id, "date": day})}
    totals: Dict[str, Dict[str, int]] = {}
    for r in db.attendance.find({"subject_id": subject_id}):
        d = totals.setdefault(r["student_id"], {"total": 0, "present": 0})
        d["total"] += 1
        d["present"] += 1 if r["present"] else 0
    rows = []
    for st in students_in(db, subject["semester"]):
        t = totals.get(st["_id"], {"total": 0, "present": 0})
        rows.append({"student_id": st["_id"], "name": st["name"], "roll_no": st.get("roll_no", ""),
                     "present": marked.get(st["_id"]), "total": t["total"],
                     "percent": percent(t["present"], t["total"]) if t["total"] else None})
    return {"subject": clean(subject), "date": day, "already_marked": bool(marked), "students": rows}


def save_attendance(db, user: dict, subject_id: str, day: str, records: Dict[str, bool]) -> dict:
    subject = get_subject_for(db, user, subject_id)
    day = parse_day(day)
    if day > date.today().isoformat():
        raise ServiceError("You cannot mark attendance for a future date")
    valid = {s["_id"]: s for s in students_in(db, subject["semester"])}
    now = utcnow()
    saved = 0
    for sid, present in records.items():
        if sid not in valid:
            continue
        db.attendance.update_one(
            {"subject_id": subject_id, "student_id": sid, "date": day},
            {"$set": {"present": bool(present), "marked_by": user["_id"], "updated_at": now},
             "$setOnInsert": {"_id": new_id()}},
            upsert=True)
        saved += 1
    for sid in records:
        if sid not in valid:
            continue
        rows = list(db.attendance.find({"subject_id": subject_id, "student_id": sid}))
        present_n = sum(1 for r in rows if r["present"])
        pct = percent(present_n, len(rows))
        if pct < LOW_ATTENDANCE:
            notify(db, sid, "Low attendance",
                   "Your attendance in %s is %s%%. The minimum is %d%%." % (subject["name"], pct, LOW_ATTENDANCE),
                   "attendance", key="lowatt:%s:%s:%s" % (subject_id, sid, day))
        elif pct == 100 and len(rows) >= 5:
            award(db, sid, "badge:perfect_att:" + subject_id, "badge", "Perfect Attendance: " + subject["name"],
                  POINTS["perfect_attendance"], "📅", "Present in every class so far")
    log_activity(db, user, "attendance_saved", "%s on %s (%d students)" % (subject["name"], day, saved))
    return {"saved": saved, "date": day}


# -------------------------------------------------------------------- exams
def create_exam(db, user: dict, subject_id: str, title: str, day: str, start_time: str,
                end_time: str, room: str, max_marks: float) -> dict:
    subject = get_subject_for(db, user, subject_id)
    exam = {"_id": new_id(), "subject_id": subject_id, "semester": subject["semester"],
            "title": title.strip(), "date": parse_day(day), "start_time": start_time,
            "end_time": end_time, "room": room.strip(), "max_marks": float(max_marks),
            "results_declared": False, "created_by": user["_id"], "created_at": utcnow()}
    db.exams.insert_one(exam)
    notify_many(db, [s["_id"] for s in students_in(db, subject["semester"])], "Exam scheduled",
                "%s — %s on %s, %s to %s" % (subject["name"], exam["title"], exam["date"], start_time, end_time), "exam")
    log_activity(db, user, "exam_created", "%s: %s" % (subject["name"], exam["title"]))
    return clean(exam)


def get_exam_for(db, user: dict, exam_id: str):
    exam = db.exams.find_one({"_id": exam_id})
    if not exam:
        raise ServiceError("Exam not found", 404)
    return exam, get_subject_for(db, user, exam["subject_id"])


def marks_sheet(db, user: dict, exam_id: str) -> dict:
    exam, subject = get_exam_for(db, user, exam_id)
    marks = {m["student_id"]: m["marks"] for m in db.marks.find({"exam_id": exam_id})}
    rows = [{"student_id": s["_id"], "name": s["name"], "roll_no": s.get("roll_no", ""),
             "marks": marks.get(s["_id"])} for s in students_in(db, subject["semester"])]
    return {"exam": clean(exam), "subject": clean(subject), "students": rows}


def save_marks(db, user: dict, exam_id: str, records: Dict[str, Optional[float]]) -> dict:
    exam, subject = get_exam_for(db, user, exam_id)
    valid = {s["_id"] for s in students_in(db, subject["semester"])}
    saved = 0
    for sid, value in records.items():
        if sid not in valid:
            continue
        if value is None:
            db.marks.delete_one({"exam_id": exam_id, "student_id": sid})
            continue
        if value < 0 or value > exam["max_marks"]:
            raise ServiceError("Marks must be between 0 and %g" % exam["max_marks"])
        db.marks.update_one({"exam_id": exam_id, "student_id": sid},
                            {"$set": {"marks": float(value), "subject_id": exam["subject_id"],
                                      "updated_at": utcnow()},
                             "$setOnInsert": {"_id": new_id()}}, upsert=True)
        saved += 1
    log_activity(db, user, "marks_saved", "%s: %s (%d students)" % (subject["name"], exam["title"], saved))
    return {"saved": saved}


def declare_results(db, user: dict, exam_id: str, declared: bool) -> dict:
    exam, subject = get_exam_for(db, user, exam_id)
    marks = list(db.marks.find({"exam_id": exam_id}))
    if declared and not marks:
        raise ServiceError("Enter marks for at least one student before declaring results")
    db.exams.update_one({"_id": exam_id}, {"$set": {"results_declared": declared}})
    if declared and not exam.get("results_declared"):
        top = max(m["marks"] for m in marks)
        for m in marks:
            pct = percent(m["marks"], exam["max_marks"])
            notify(db, m["student_id"], "Results declared",
                   "%s — %s: you scored %g/%g" % (subject["name"], exam["title"], m["marks"], exam["max_marks"]),
                   "result", key="result:" + exam_id)
            if pct >= DISTINCTION_PERCENT:
                award(db, m["student_id"], "exam:%s:distinction" % exam_id, "badge",
                      "Distinction: %s" % subject["name"], POINTS["distinction"], "🎓",
                      "%s%% in %s" % (pct, exam["title"]))
            if m["marks"] == top and top > 0:
                award(db, m["student_id"], "exam:%s:topper" % exam_id, "badge",
                      "Subject Topper: %s" % subject["name"], POINTS["topper"], "🏆",
                      "Highest score in %s" % exam["title"])
    log_activity(db, user, "results_declared" if declared else "results_withdrawn",
                 "%s: %s" % (subject["name"], exam["title"]))
    return {"results_declared": declared}


def student_exams(db, student: dict) -> List[dict]:
    subjects = {s["_id"]: s for s in db.subjects.find({"semester": student.get("semester")})}
    if not subjects:
        return []
    exams = list(db.exams.find({"subject_id": {"$in": list(subjects)}}).sort("date", 1))
    my = {m["exam_id"]: m for m in db.marks.find({"student_id": student["_id"]})}
    out = []
    for e in exams:
        item = clean(e)
        item["subject_name"] = subjects[e["subject_id"]]["name"]
        item["marks"] = item["percent"] = None
        if e.get("results_declared") and e["_id"] in my:       # marks stay hidden until declared
            item["marks"] = my[e["_id"]]["marks"]
            item["percent"] = percent(item["marks"], e["max_marks"])
        out.append(item)
    return out


def subject_leaderboard(db, subject_id: str) -> dict:
    """Rankings appear ONLY after at least one exam of the subject has declared results."""
    subject = db.subjects.find_one({"_id": subject_id})
    if not subject:
        raise ServiceError("Subject not found", 404)
    exams = list(db.exams.find({"subject_id": subject_id, "results_declared": True}))
    base = {"subject": clean(subject), "declared": bool(exams), "rows": []}
    if not exams:
        return base
    max_of = {e["_id"]: e["max_marks"] for e in exams}
    agg: Dict[str, Dict[str, float]] = {}
    for m in db.marks.find({"exam_id": {"$in": list(max_of)}}):
        d = agg.setdefault(m["student_id"], {"got": 0.0, "max": 0.0, "exams": 0})
        d["got"] += m["marks"]
        d["max"] += max_of[m["exam_id"]]
        d["exams"] += 1
    users = {u["_id"]: u for u in db.users.find({"role": "student", "semester": subject["semester"]})}
    rows = [{"student_id": sid, "name": users[sid]["name"], "roll_no": users[sid].get("roll_no", ""),
             "percent": percent(d["got"], d["max"]), "total": d["got"], "out_of": d["max"], "exams": d["exams"]}
            for sid, d in agg.items() if sid in users]
    rows.sort(key=lambda r: (-r["percent"], r["name"]))
    rank, prev = 0, None
    for i, r in enumerate(rows, 1):
        if r["percent"] != prev:
            rank, prev = i, r["percent"]
        r["rank"] = rank
    base["rows"] = rows
    return base


def leaderboard_subjects(db, semester: int) -> List[dict]:
    out = []
    for s in db.subjects.find({"semester": semester}).sort("name", 1):
        declared = db.exams.count_documents({"subject_id": s["_id"], "results_declared": True}) > 0
        out.append({"id": s["_id"], "name": s["name"], "declared": declared})
    return out


# ------------------------------------------------------------- announcements
def post_announcement(db, user: dict, title: str, body: str, audience: str,
                      semester: Optional[int] = None, subject_id: Optional[str] = None) -> dict:
    doc = {"_id": new_id(), "title": title.strip(), "body": body.strip(), "audience": audience,
           "author_id": user["_id"], "author_name": user["name"], "author_role": user["role"],
           "created_at": utcnow()}
    if audience == "subject":
        subject = get_subject_for(db, user, subject_id or "")
        doc.update(subject_id=subject_id, subject_name=subject["name"], semester=subject["semester"])
        targets = students_in(db, subject["semester"])
    elif audience == "semester":
        if user["role"] != "admin":
            raise ServiceError("Teachers can post to one of their subjects only", 403)
        doc["semester"] = semester
        targets = students_in(db, semester)
    elif audience == "all":
        if user["role"] != "admin":
            raise ServiceError("Teachers can post to one of their subjects only", 403)
        targets = list(db.users.find({"role": "student", "active": True}))
    else:
        raise ServiceError("Unknown audience")
    db.announcements.insert_one(doc)
    notify_many(db, [t["_id"] for t in targets], "Announcement: " + doc["title"], doc["body"][:140], "announcement")
    log_activity(db, user, "announcement_posted", doc["title"])
    return clean(doc)


def announcements_for(db, student: dict, limit: int = 30) -> List[dict]:
    subject_ids = [s["_id"] for s in db.subjects.find({"semester": student.get("semester")})]
    rows = db.announcements.find({"$or": [
        {"audience": "all"},
        {"audience": "semester", "semester": student.get("semester")},
        {"audience": "subject", "subject_id": {"$in": subject_ids}},
    ]}).sort("created_at", -1).limit(limit)
    return clean(list(rows))


# --------------------------------------------------------------- assignments
def create_assignment(db, user: dict, subject_id: str, title: str, description: str,
                      due_at: datetime, max_marks: float) -> dict:
    subject = get_subject_for(db, user, subject_id)
    due = as_utc(due_at)
    if due <= utcnow():
        raise ServiceError("The deadline must be in the future")
    doc = {"_id": new_id(), "subject_id": subject_id,
           "teacher_id": subject.get("teacher_id") or user["_id"], "title": title.strip(),
           "description": description.strip(), "due_at": due, "max_marks": float(max_marks),
           "status": "open", "created_at": utcnow()}
    db.assignments.insert_one(doc)
    notify_many(db, [s["_id"] for s in students_in(db, subject["semester"])], "New assignment",
                "%s: %s (due %s UTC)" % (subject["name"], doc["title"], due.strftime("%d %b %H:%M")), "assignment")
    log_activity(db, user, "assignment_created", "%s: %s" % (subject["name"], doc["title"]))
    return clean(doc)


def update_assignment(db, user: dict, assignment_id: str, changes: dict) -> dict:
    a = db.assignments.find_one({"_id": assignment_id})
    if not a:
        raise ServiceError("Assignment not found", 404)
    subject = get_subject_for(db, user, a["subject_id"])
    sets = {}
    for key in ("title", "description", "max_marks", "status"):
        if changes.get(key) is not None:
            sets[key] = changes[key]
    if sets.get("status") not in (None, "open", "closed"):
        raise ServiceError("Status must be open or closed")
    if changes.get("due_at") is not None:
        sets["due_at"] = as_utc(changes["due_at"])
    if not sets:
        return clean(a)
    db.assignments.update_one({"_id": assignment_id}, {"$set": sets})
    ids = [s["_id"] for s in students_in(db, subject["semester"])]
    if "due_at" in sets and sets["due_at"] != as_utc(a["due_at"]):
        notify_many(db, ids, "Deadline changed", "%s: %s is now due %s UTC" % (
            subject["name"], a["title"], sets["due_at"].strftime("%d %b %H:%M")), "assignment")
    if sets.get("status") and sets["status"] != a.get("status"):
        log_activity(db, user, "assignment_" + sets["status"], a["title"])
    return clean(db.assignments.find_one({"_id": assignment_id}))


def delete_assignment(db, user: dict, assignment_id: str, upload_dir=None) -> None:
    a = db.assignments.find_one({"_id": assignment_id})
    if not a:
        raise ServiceError("Assignment not found", 404)
    get_subject_for(db, user, a["subject_id"])
    for s in db.submissions.find({"assignment_id": assignment_id}):
        for att in s.get("history", []):
            _remove_file(upload_dir, att.get("file_id"))
    db.submissions.delete_many({"assignment_id": assignment_id})
    db.assignments.delete_one({"_id": assignment_id})
    log_activity(db, user, "assignment_deleted", a["title"])


def _remove_file(upload_dir, file_id) -> None:
    if upload_dir and file_id:
        try:
            (upload_dir / file_id).unlink()
        except OSError:
            pass


def assignment_rows(db, subjects: List[dict], now: Optional[datetime] = None) -> List[dict]:
    """Assignments of the given subjects with live submission progress."""
    now = now or utcnow()
    out = []
    for subj in subjects:
        total = len(students_in(db, subj["semester"]))
        for a in db.assignments.find({"subject_id": subj["_id"]}).sort("due_at", 1):
            subs = list(db.submissions.find({"assignment_id": a["_id"]}))
            late = sum(1 for s in subs if not s["on_time"])
            item = clean(a)
            item.update({
                "subject_name": subj["name"], "semester": subj["semester"], "students": total,
                "submitted": len(subs), "on_time": len(subs) - late, "late": late,
                "not_submitted": max(total - len(subs), 0),
                "graded": sum(1 for s in subs if s["status"] == "graded"),
                "overdue": now > as_utc(a["due_at"]) and a["status"] == "open",
                "progress": percent(len(subs), total),
            })
            out.append(item)
    return out


def assignment_submissions(db, user: dict, assignment_id: str) -> dict:
    a = db.assignments.find_one({"_id": assignment_id})
    if not a:
        raise ServiceError("Assignment not found", 404)
    subject = get_subject_for(db, user, a["subject_id"])
    subs = {s["student_id"]: s for s in db.submissions.find({"assignment_id": assignment_id})}
    now = utcnow()
    rows = []
    for st in students_in(db, subject["semester"]):
        sub = subs.get(st["_id"])
        rows.append({"student_id": st["_id"], "name": st["name"], "roll_no": st.get("roll_no", ""),
                     "state": assignment_state(a, sub, now), "submission": clean(sub) if sub else None})
    return {"assignment": clean(a), "subject": clean(subject), "rows": rows}


def grade_submission(db, user: dict, submission_id: str, marks: float, feedback: str) -> dict:
    sub = db.submissions.find_one({"_id": submission_id})
    if not sub:
        raise ServiceError("Submission not found", 404)
    a = db.assignments.find_one({"_id": sub["assignment_id"]})
    get_subject_for(db, user, a["subject_id"])
    if marks < 0 or marks > a["max_marks"]:
        raise ServiceError("Marks must be between 0 and %g" % a["max_marks"])
    db.submissions.update_one({"_id": submission_id}, {"$set": {
        "marks": float(marks), "feedback": feedback.strip(), "status": "graded", "graded_at": utcnow()}})
    notify(db, sub["student_id"], "Assignment graded",
           "%s: %g/%g" % (a["title"], marks, a["max_marks"]), "grade")
    log_activity(db, user, "submission_graded", a["title"])
    return clean(db.submissions.find_one({"_id": submission_id}))


# --------------------------------------------------------------- automation
def run_automation(db, now: Optional[datetime] = None) -> dict:
    """
    Safe to run as often as you like (every notification has a unique key):
      * 24-hour deadline reminders for students who have not submitted
      * one overdue notice for work that is past its deadline (last 7 days)
    Pending / overdue / late status is computed on every read, so it never goes stale.
    """
    now = now or utcnow()
    reminders = overdue = 0
    for a in db.assignments.find({"status": "open"}):
        due = as_utc(a["due_at"])
        if not (now - timedelta(days=7) <= due <= now + timedelta(hours=24)):
            continue
        subject = db.subjects.find_one({"_id": a["subject_id"]})
        if not subject:
            continue
        done = {s["student_id"] for s in db.submissions.find({"assignment_id": a["_id"]})}
        for st in students_in(db, subject["semester"]):
            if st["_id"] in done:
                continue
            if due > now:
                hours = max(int((due - now).total_seconds() // 3600), 0)
                if notify(db, st["_id"], "Deadline reminder",
                          "“%s” (%s) is due in about %d hour(s)." % (a["title"], subject["name"], hours),
                          "reminder", key="remind24:%s:%s" % (a["_id"], st["_id"])):
                    reminders += 1
            elif notify(db, st["_id"], "Assignment overdue",
                        "“%s” (%s) is past its deadline. You can still submit it late." % (a["title"], subject["name"]),
                        "overdue", key="overdue:%s:%s" % (a["_id"], st["_id"])):
                overdue += 1
    return {"reminders": reminders, "overdue_notices": overdue, "ran_at": clean(now)}


# ---------------------------------------------------------------- dashboards
def student_dashboard(db, student: dict) -> dict:
    now = utcnow()
    items = student_assignments(db, student, now)
    counts = {k: sum(1 for i in items if i["state"] == k) for k in ("pending", "overdue", "submitted", "late", "missed")}
    open_items = [i for i in items if i["state"] in ("overdue", "pending")]
    order = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
    open_items.sort(key=lambda i: (order[i["priority"]], i["due_at"]))
    att = attendance_summary(db, student)
    att_total = sum(a["total"] for a in att)
    att_present = sum(a["present"] for a in att)
    today = date.today().isoformat()
    exams = [e for e in student_exams(db, student) if e["date"] >= today][:5]
    rewards = student_rewards(db, student)
    return {
        "student": clean(student),
        "counts": counts,
        "total_assignments": len(items),
        "completion": percent(counts["submitted"] + counts["late"], len(items)),
        "attendance_percent": percent(att_present, att_total) if att_total else None,
        "attendance": att,
        "priorities": open_items[:6],
        "upcoming_exams": exams,
        "announcements": announcements_for(db, student, 4),
        "points": rewards["points"], "level": rewards["level"], "level_progress": rewards["level_progress"],
        "badge_count": len(rewards["badges"]),
    }


def teacher_dashboard(db, teacher: dict) -> dict:
    subjects = list(db.subjects.find({"teacher_id": teacher["_id"]}).sort("name", 1))
    rows = assignment_rows(db, subjects)
    ids = [s["_id"] for s in subjects]
    ungraded = db.submissions.count_documents({"subject_id": {"$in": ids}, "status": "submitted"}) if ids else 0
    att = list(db.attendance.find({"subject_id": {"$in": ids}})) if ids else []
    recent = list(db.submissions.find({"subject_id": {"$in": ids}}).sort("submitted_at", -1).limit(8)) if ids else []
    names = {u["_id"]: u["name"] for u in db.users.find({"_id": {"$in": [r["student_id"] for r in recent]}})}
    a_map = {a["_id"]: a["title"] for a in db.assignments.find({"subject_id": {"$in": ids}})} if ids else {}
    open_rows = sorted([r for r in rows if r["status"] == "open"], key=lambda r: r["due_at"])
    return {
        "subjects": [dict(clean(s), students=len(students_in(db, s["semester"]))) for s in subjects],
        "assignment_count": len(rows),
        "open_count": len(open_rows),
        "awaiting_grading": ungraded,
        "attendance_percent": percent(sum(1 for r in att if r["present"]), len(att)) if att else None,
        "deadlines": open_rows[:6],
        "recent_submissions": [dict(clean(s), student_name=names.get(s["student_id"], "?"),
                                    assignment_title=a_map.get(s["assignment_id"], "")) for s in recent],
    }


def performance_report(db) -> dict:
    """Academic performance for the admin: per subject and per student."""
    subjects = list(db.subjects.find({}).sort([("semester", 1), ("name", 1)]))
    students = list(db.users.find({"role": "student"}).sort("name", 1))
    exams = {e["_id"]: e for e in db.exams.find({"results_declared": True})}
    marks = list(db.marks.find({"exam_id": {"$in": list(exams)}})) if exams else []
    by_subject: Dict[str, List[float]] = {}
    by_student: Dict[str, List[float]] = {}
    for m in marks:
        pct = percent(m["marks"], exams[m["exam_id"]]["max_marks"])
        by_subject.setdefault(exams[m["exam_id"]]["subject_id"], []).append(pct)
        by_student.setdefault(m["student_id"], []).append(pct)
    att_s: Dict[str, List[int]] = {}
    att_u: Dict[str, List[int]] = {}
    for r in db.attendance.find({}):
        for bucket, key in ((att_s, r["subject_id"]), (att_u, r["student_id"])):
            d = bucket.setdefault(key, [0, 0])
            d[0] += 1 if r["present"] else 0
            d[1] += 1
    sub_by_subject: Dict[str, List[int]] = {}
    sub_by_student: Dict[str, List[int]] = {}
    for s in db.submissions.find({}):
        for bucket, key in ((sub_by_subject, s["subject_id"]), (sub_by_student, s["student_id"])):
            d = bucket.setdefault(key, [0, 0])
            d[0] += 1 if s["on_time"] else 0
            d[1] += 1
    assign_count: Dict[str, int] = {}
    for a in db.assignments.find({}):
        assign_count[a["subject_id"]] = assign_count.get(a["subject_id"], 0) + 1
    teachers = {u["_id"]: u["name"] for u in db.users.find({"role": "teacher"})}
    sem_students: Dict[int, int] = {}
    for st in students:
        sem_students[st.get("semester")] = sem_students.get(st.get("semester"), 0) + 1
    subj_rows = []
    for s in subjects:
        sc = by_subject.get(s["_id"], [])
        a = att_s.get(s["_id"])
        expected = assign_count.get(s["_id"], 0) * sem_students.get(s["semester"], 0)
        got = sub_by_subject.get(s["_id"], [0, 0])[1]
        subj_rows.append({"id": s["_id"], "name": s["name"], "semester": s["semester"],
                          "teacher": teachers.get(s.get("teacher_id"), "Unassigned"),
                          "average_percent": round(sum(sc) / len(sc), 1) if sc else None,
                          "attendance_percent": percent(a[0], a[1]) if a else None,
                          "submission_rate": percent(got, expected) if expected else None})
    stu_rows = []
    for st in students:
        sc = by_student.get(st["_id"], [])
        a = att_u.get(st["_id"])
        sb = sub_by_student.get(st["_id"])
        stu_rows.append({"id": st["_id"], "name": st["name"], "roll_no": st.get("roll_no", ""),
                         "semester": st.get("semester"), "active": st.get("active", True),
                         "average_percent": round(sum(sc) / len(sc), 1) if sc else None,
                         "attendance_percent": percent(a[0], a[1]) if a else None,
                         "on_time_rate": percent(sb[0], sb[1]) if sb else None,
                         "points": st.get("points", 0)})
    return {"subjects": subj_rows, "students": stu_rows}


def admin_dashboard(db) -> dict:
    now = utcnow()
    users = list(db.users.find({}))
    subs = list(db.submissions.find({}))
    att = list(db.attendance.find({}))
    days = [(now.date() - timedelta(days=i)) for i in range(6, -1, -1)]
    per_day = {d.isoformat(): 0 for d in days}
    for s in subs:
        key = as_utc(s["submitted_at"]).date().isoformat()
        if key in per_day:
            per_day[key] += 1
    on_time = sum(1 for s in subs if s["on_time"])
    return {
        "counts": {
            "students": sum(1 for u in users if u["role"] == "student"),
            "teachers": sum(1 for u in users if u["role"] == "teacher"),
            "subjects": db.subjects.count_documents({}),
            "assignments": db.assignments.count_documents({}),
            "submissions": len(subs),
            "exams": db.exams.count_documents({}),
            "results_declared": db.exams.count_documents({"results_declared": True}),
        },
        "submission_mix": {"on_time": on_time, "late": len(subs) - on_time},
        "attendance_percent": percent(sum(1 for r in att if r["present"]), len(att)) if att else None,
        "submissions_per_day": per_day,
        "activity": clean(list(db.activity.find({}).sort("created_at", -1).limit(15))),
        "performance": performance_report(db)["subjects"],
    }


# --------------------------------------------------------- account management
def create_user(db, hasher, name: str, email: str, password: str, role: str,
                semester: Optional[int] = None, roll_no: str = "") -> dict:
    email = email.strip().lower()
    if role not in ("student", "teacher", "admin"):
        raise ServiceError("Unknown role")
    if role == "student" and not semester:
        raise ServiceError("Choose a semester for the student")
    if len(password) < 6:
        raise ServiceError("Password needs at least 6 characters")
    if db.users.find_one({"email": email}):
        raise ServiceError("An account with this email already exists", 409)
    user = {"_id": new_id(), "name": name.strip(), "email": email, "password_hash": hasher(password),
            "role": role, "active": True, "created_at": utcnow()}
    if role == "student":
        user.update(semester=int(semester), roll_no=roll_no.strip(), points=0)
    try:
        db.users.insert_one(user)
    except Exception as exc:  # pragma: no cover
        if _is_duplicate(exc):
            raise ServiceError("An account with this email already exists", 409)
        raise
    return user


def delete_user(db, admin: dict, user_id: str, upload_dir=None) -> None:
    user = db.users.find_one({"_id": user_id})
    if not user:
        raise ServiceError("User not found", 404)
    if user["_id"] == admin["_id"]:
        raise ServiceError("You cannot delete your own account")
    if user["role"] == "student":
        for s in db.submissions.find({"student_id": user_id}):
            for att in s.get("history", []):
                _remove_file(upload_dir, att.get("file_id"))
        for col in ("submissions", "attendance", "marks", "rewards"):
            db[col].delete_many({"student_id": user_id})
    elif user["role"] == "teacher":
        db.subjects.update_many({"teacher_id": user_id}, {"$set": {"teacher_id": None}})
    db.notifications.delete_many({"user_id": user_id})
    db.users.delete_one({"_id": user_id})
    log_activity(db, admin, "user_deleted", "%s (%s)" % (user["name"], user["role"]))


def delete_subject(db, admin: dict, subject_id: str, upload_dir=None) -> None:
    subject = db.subjects.find_one({"_id": subject_id})
    if not subject:
        raise ServiceError("Subject not found", 404)
    for a in list(db.assignments.find({"subject_id": subject_id})):
        delete_assignment(db, admin, a["_id"], upload_dir)
    for e in list(db.exams.find({"subject_id": subject_id})):
        db.marks.delete_many({"exam_id": e["_id"]})
    db.exams.delete_many({"subject_id": subject_id})
    db.attendance.delete_many({"subject_id": subject_id})
    db.announcements.delete_many({"subject_id": subject_id})
    db.subjects.delete_one({"_id": subject_id})
    log_activity(db, admin, "subject_deleted", subject["name"])