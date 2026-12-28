"""Endpoints every logged-in role uses: notifications, file download, subject list."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from .. import config, services
from ..deps import current_user, db_dep

router = APIRouter(prefix="/api", tags=["common"])


@router.get("/notifications")
def notifications(user: dict = Depends(current_user), db=Depends(db_dep)):
    rows = list(db.notifications.find({"user_id": user["_id"]}).sort("created_at", -1).limit(40))
    unread = db.notifications.count_documents({"user_id": user["_id"], "read": False})
    return {"unread": unread, "items": services.clean(rows)}


@router.post("/notifications/read")
def mark_read(user: dict = Depends(current_user), db=Depends(db_dep)):
    db.notifications.update_many({"user_id": user["_id"], "read": False}, {"$set": {"read": True}})
    return {"ok": True}


@router.get("/submissions/{submission_id}/file")
def download(submission_id: str, attempt: int = -1, user: dict = Depends(current_user), db=Depends(db_dep)):
    sub = db.submissions.find_one({"_id": submission_id})
    if not sub:
        raise HTTPException(404, "Submission not found")
    if user["role"] == "student" and sub["student_id"] != user["_id"]:
        raise HTTPException(403, "Not your submission")
    if user["role"] == "teacher":
        services.get_subject_for(db, user, sub["subject_id"])
    history = sub.get("history", [])
    try:
        item = history[attempt]
    except IndexError:
        raise HTTPException(404, "Attempt not found")
    if not item.get("file_id"):
        raise HTTPException(404, "No file was attached")
    path = config.UPLOAD_DIR / item["file_id"]
    if not path.exists():
        raise HTTPException(404, "File is missing on the server")
    return FileResponse(path, filename=item.get("file_name") or item["file_id"])