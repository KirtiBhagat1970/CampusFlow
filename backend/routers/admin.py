from fastapi import APIRouter, Depends, HTTPException

from .. import config, security, services
from ..deps import admin_only, db_dep
from ..schemas import (AnnouncementIn, SubjectIn, SubjectUpdateIn, UserCreateIn, UserUpdateIn)

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/dashboard")
def dashboard(user: dict = Depends(admin_only), db=Depends(db_dep)):
    return services.admin_dashboard(db)


@router.post("/automation/run")
def run_automation(user: dict = Depends(admin_only), db=Depends(db_dep)):
    result = services.run_automation(db)
    services.log_activity(db, user, "automation_run", "%d reminders, %d overdue notices" % (
        result["reminders"], result["overdue_notices"]))
    return result


# ---- users
@router.get("/users")
def users(role: str = "", user: dict = Depends(admin_only), db=Depends(db_dep)):
    query = {"role": role} if role else {}
    return services.clean(list(db.users.find(query).sort([("role", 1), ("name", 1)])))


@router.post("/users")
def create_user(body: UserCreateIn, user: dict = Depends(admin_only), db=Depends(db_dep)):
    created = services.create_user(db, security.hash_password, body.name, body.email, body.password,
                                   body.role, body.semester, body.roll_no)
    services.log_activity(db, user, "user_created", "%s (%s)" % (created["name"], created["role"]))
    return services.clean(created)


@router.patch("/users/{user_id}")
def update_user(user_id: str, body: UserUpdateIn, user: dict = Depends(admin_only), db=Depends(db_dep)):
    target = db.users.find_one({"_id": user_id})
    if not target:
        raise HTTPException(404, "User not found")
    sets = {}
    for key in ("name", "roll_no", "active"):
        value = getattr(body, key)
        if value is not None:
            sets[key] = value
    if body.semester is not None and target["role"] == "student":
        sets["semester"] = body.semester
    if body.password:
        sets["password_hash"] = security.hash_password(body.password)
    if sets.get("active") is False and target["_id"] == user["_id"]:
        raise HTTPException(400, "You cannot deactivate your own account")
    if sets:
        db.users.update_one({"_id": user_id}, {"$set": sets})
        services.log_activity(db, user, "user_updated", target["name"])
    return services.clean(db.users.find_one({"_id": user_id}))


@router.delete("/users/{user_id}")
def delete_user(user_id: str, user: dict = Depends(admin_only), db=Depends(db_dep)):
    services.delete_user(db, user, user_id, config.UPLOAD_DIR)
    return {"ok": True}


# ---- subjects
@router.get("/subjects")
def subjects(user: dict = Depends(admin_only), db=Depends(db_dep)):
    names = {u["_id"]: u["name"] for u in db.users.find({"role": "teacher"})}
    rows = db.subjects.find({}).sort([("semester", 1), ("name", 1)])
    return [dict(services.clean(s), teacher_name=names.get(s.get("teacher_id"), "Unassigned"),
                 students=len(services.students_in(db, s["semester"]))) for s in rows]


def _check_teacher(db, teacher_id):
    if teacher_id and not db.users.find_one({"_id": teacher_id, "role": "teacher"}):
        raise HTTPException(400, "Choose a valid teacher")


@router.post("/subjects")
def create_subject(body: SubjectIn, user: dict = Depends(admin_only), db=Depends(db_dep)):
    _check_teacher(db, body.teacher_id)
    doc = {"_id": services.new_id(), "name": body.name.strip(), "code": body.code.strip(),
           "semester": body.semester, "teacher_id": body.teacher_id or None,
           "created_at": services.utcnow()}
    db.subjects.insert_one(doc)
    services.log_activity(db, user, "subject_created", doc["name"])
    return services.clean(doc)


@router.patch("/subjects/{subject_id}")
def update_subject(subject_id: str, body: SubjectUpdateIn, user: dict = Depends(admin_only), db=Depends(db_dep)):
    if not db.subjects.find_one({"_id": subject_id}):
        raise HTTPException(404, "Subject not found")
    sets = {k: v for k, v in (("name", body.name), ("code", body.code), ("semester", body.semester)) if v is not None}
    if body.unassign:
        sets["teacher_id"] = None
    elif body.teacher_id is not None:
        _check_teacher(db, body.teacher_id)
        sets["teacher_id"] = body.teacher_id
        db.assignments.update_many({"subject_id": subject_id}, {"$set": {"teacher_id": body.teacher_id}})
    if sets:
        db.subjects.update_one({"_id": subject_id}, {"$set": sets})
        services.log_activity(db, user, "subject_updated", sets.get("name", subject_id))
    return services.clean(db.subjects.find_one({"_id": subject_id}))


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: str, user: dict = Depends(admin_only), db=Depends(db_dep)):
    services.delete_subject(db, user, subject_id, config.UPLOAD_DIR)
    return {"ok": True}


# ---- monitoring
@router.get("/assignments")
def assignments(user: dict = Depends(admin_only), db=Depends(db_dep)):
    rows = services.assignment_rows(db, list(db.subjects.find({})))
    teachers = {u["_id"]: u["name"] for u in db.users.find({"role": "teacher"})}
    for r in rows:
        r["teacher_name"] = teachers.get(r.get("teacher_id"), "Unassigned")
    rows.sort(key=lambda r: r["due_at"], reverse=True)
    return rows


@router.delete("/assignments/{assignment_id}")
def delete_assignment(assignment_id: str, user: dict = Depends(admin_only), db=Depends(db_dep)):
    services.delete_assignment(db, user, assignment_id, config.UPLOAD_DIR)
    return {"ok": True}


@router.get("/submissions")
def submissions(user: dict = Depends(admin_only), db=Depends(db_dep)):
    rows = list(db.submissions.find({}).sort("submitted_at", -1).limit(200))
    users = {u["_id"]: u["name"] for u in db.users.find({})}
    assigns = {a["_id"]: a for a in db.assignments.find({})}
    subjects = {s["_id"]: s["name"] for s in db.subjects.find({})}
    return [dict(services.clean(r), student_name=users.get(r["student_id"], "?"),
                 assignment_title=assigns.get(r["assignment_id"], {}).get("title", "?"),
                 subject_name=subjects.get(r["subject_id"], "?"),
                 attempts=len(r.get("history", []))) for r in rows]


@router.get("/attendance")
def attendance(user: dict = Depends(admin_only), db=Depends(db_dep)):
    out = []
    for s in db.subjects.find({}).sort([("semester", 1), ("name", 1)]):
        rows = list(db.attendance.find({"subject_id": s["_id"]}))
        days = len({r["date"] for r in rows})
        low = {}
        per: dict = {}
        for r in rows:
            d = per.setdefault(r["student_id"], [0, 0])
            d[0] += 1 if r["present"] else 0
            d[1] += 1
        for sid, (p, t) in per.items():
            if services.percent(p, t) < services.LOW_ATTENDANCE:
                low[sid] = services.percent(p, t)
        out.append({"subject_id": s["_id"], "subject_name": s["name"], "semester": s["semester"],
                    "classes_held": days,
                    "percent": services.percent(sum(1 for r in rows if r["present"]), len(rows)) if rows else None,
                    "students_below_minimum": len(low)})
    return out


@router.get("/performance")
def performance(user: dict = Depends(admin_only), db=Depends(db_dep)):
    return services.performance_report(db)


@router.get("/activity")
def activity(user: dict = Depends(admin_only), db=Depends(db_dep)):
    return services.clean(list(db.activity.find({}).sort("created_at", -1).limit(150)))


@router.get("/announcements")
def announcements(user: dict = Depends(admin_only), db=Depends(db_dep)):
    return services.clean(list(db.announcements.find({}).sort("created_at", -1).limit(50)))


@router.post("/announcements")
def post_announcement(body: AnnouncementIn, user: dict = Depends(admin_only), db=Depends(db_dep)):
    return services.post_announcement(db, user, body.title, body.body, body.audience,
                                      body.semester, body.subject_id)