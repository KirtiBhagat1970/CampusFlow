from fastapi import APIRouter, Depends

from .. import config, services
from ..deps import db_dep, teacher_only
from ..schemas import (AnnouncementIn, AssignmentIn, AssignmentUpdateIn, AttendanceIn, DeclareIn,
                       ExamIn, GradeIn, MarksIn)

router = APIRouter(prefix="/api/teacher", tags=["teacher"])


def _own_subjects(db, user):
    return list(db.subjects.find({"teacher_id": user["_id"]}).sort("name", 1))


@router.get("/dashboard")
def dashboard(user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.teacher_dashboard(db, user)


@router.get("/subjects")
def subjects(user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return [dict(services.clean(s), students=len(services.students_in(db, s["semester"])))
            for s in _own_subjects(db, user)]


@router.get("/assignments")
def assignments(user: dict = Depends(teacher_only), db=Depends(db_dep)):
    rows = services.assignment_rows(db, _own_subjects(db, user))
    rows.sort(key=lambda r: r["due_at"], reverse=True)
    return rows


@router.post("/assignments")
def create_assignment(body: AssignmentIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.create_assignment(db, user, body.subject_id, body.title, body.description,
                                      body.due_at, body.max_marks)


@router.patch("/assignments/{assignment_id}")
def update_assignment(assignment_id: str, body: AssignmentUpdateIn, user: dict = Depends(teacher_only),
                      db=Depends(db_dep)):
    return services.update_assignment(db, user, assignment_id, body.model_dump())


@router.delete("/assignments/{assignment_id}")
def delete_assignment(assignment_id: str, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    services.delete_assignment(db, user, assignment_id, config.UPLOAD_DIR)
    return {"ok": True}


@router.get("/assignments/{assignment_id}/submissions")
def submissions(assignment_id: str, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.assignment_submissions(db, user, assignment_id)


@router.post("/submissions/{submission_id}/grade")
def grade(submission_id: str, body: GradeIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.grade_submission(db, user, submission_id, body.marks, body.feedback)


@router.get("/attendance")
def attendance_sheet(subject_id: str, date: str, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.attendance_sheet(db, user, subject_id, date)


@router.post("/attendance")
def save_attendance(body: AttendanceIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.save_attendance(db, user, body.subject_id, body.date, body.records)


@router.get("/exams")
def exams(user: dict = Depends(teacher_only), db=Depends(db_dep)):
    subjects_ = _own_subjects(db, user)
    names = {s["_id"]: s["name"] for s in subjects_}
    rows = db.exams.find({"subject_id": {"$in": list(names)}}).sort("date", 1) if names else []
    return [dict(services.clean(e), subject_name=names[e["subject_id"]],
                 marks_entered=db.marks.count_documents({"exam_id": e["_id"]})) for e in rows]


@router.post("/exams")
def create_exam(body: ExamIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.create_exam(db, user, body.subject_id, body.title, body.date, body.start_time,
                                body.end_time, body.room, body.max_marks)


@router.get("/exams/{exam_id}/marks")
def marks_sheet(exam_id: str, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.marks_sheet(db, user, exam_id)


@router.post("/exams/{exam_id}/marks")
def save_marks(exam_id: str, body: MarksIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.save_marks(db, user, exam_id, body.records)


@router.post("/exams/{exam_id}/declare")
def declare(exam_id: str, body: DeclareIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.declare_results(db, user, exam_id, body.declared)


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: str, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    services.get_exam_for(db, user, exam_id)
    db.marks.delete_many({"exam_id": exam_id})
    db.exams.delete_one({"_id": exam_id})
    return {"ok": True}


@router.get("/announcements")
def my_announcements(user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.clean(list(db.announcements.find({"author_id": user["_id"]}).sort("created_at", -1).limit(30)))


@router.post("/announcements")
def post_announcement(body: AnnouncementIn, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    return services.post_announcement(db, user, body.title, body.body, "subject", None, body.subject_id)


@router.get("/leaderboard/{subject_id}")
def leaderboard(subject_id: str, user: dict = Depends(teacher_only), db=Depends(db_dep)):
    services.get_subject_for(db, user, subject_id)
    return services.subject_leaderboard(db, subject_id)