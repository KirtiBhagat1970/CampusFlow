import re
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from .. import config, services
from ..deps import db_dep, student_only

router = APIRouter(prefix="/api/student", tags=["student"])


@router.get("/dashboard")
def dashboard(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.student_dashboard(db, user)


@router.get("/assignments")
def assignments(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.student_assignments(db, user)


@router.post("/assignments/{assignment_id}/submit")
async def submit(assignment_id: str, text: str = Form(""), file: Optional[UploadFile] = File(None),
                 user: dict = Depends(student_only), db=Depends(db_dep)):
    file_name = file_id = None
    if file is not None and file.filename:
        ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in config.ALLOWED_EXTENSIONS:
            raise HTTPException(400, "This file type is not allowed")
        data = await file.read()
        if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(400, "File is larger than %d MB" % config.MAX_UPLOAD_MB)
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename)[-80:]
        file_name, file_id = file.filename, services.new_id() + "_" + safe
        config.UPLOAD_DIR.mkdir(exist_ok=True)
        (config.UPLOAD_DIR / file_id).write_bytes(data)
    try:
        return services.submit_assignment(db, user, assignment_id, text, file_name, file_id)
    except services.ServiceError:
        if file_id:                     # do not keep files from rejected submissions
            services._remove_file(config.UPLOAD_DIR, file_id)
        raise


@router.get("/history")
def history(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.student_history(db, user)


@router.get("/attendance")
def attendance(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.attendance_summary(db, user)


@router.get("/exams")
def exams(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.student_exams(db, user)


@router.get("/leaderboard")
def leaderboard_subjects(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.leaderboard_subjects(db, user["semester"])


@router.get("/leaderboard/{subject_id}")
def leaderboard(subject_id: str, user: dict = Depends(student_only), db=Depends(db_dep)):
    board = services.subject_leaderboard(db, subject_id)
    if board["subject"]["semester"] != user["semester"]:
        raise HTTPException(403, "This subject is not part of your semester")
    return board


@router.get("/rewards")
def rewards(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.student_rewards(db, user)


@router.get("/rewards/unseen")
def unseen(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.pop_unseen_rewards(db, user["_id"])


@router.get("/announcements")
def announcements(user: dict = Depends(student_only), db=Depends(db_dep)):
    return services.announcements_for(db, user)