"""MongoDB connection and indexes."""
from pymongo import ASCENDING, MongoClient

from . import config

_client = None
_db = None


def get_db():
    global _client, _db
    if _db is None:
        _client = MongoClient(config.MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=5000)
        _db = _client[config.MONGO_DB]
    return _db


def ping() -> None:
    """Raises if MongoDB cannot be reached."""
    get_db().command("ping")


def ensure_indexes(db) -> None:
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.subjects.create_index([("semester", ASCENDING)])
    db.assignments.create_index([("subject_id", ASCENDING), ("due_at", ASCENDING)])
    db.submissions.create_index([("assignment_id", ASCENDING), ("student_id", ASCENDING)], unique=True)
    db.attendance.create_index(
        [("subject_id", ASCENDING), ("student_id", ASCENDING), ("date", ASCENDING)], unique=True
    )
    db.marks.create_index([("exam_id", ASCENDING), ("student_id", ASCENDING)], unique=True)
    db.rewards.create_index([("student_id", ASCENDING), ("key", ASCENDING)], unique=True)
    db.notifications.create_index([("user_id", ASCENDING), ("created_at", ASCENDING)])
    db.notifications.create_index(
        [("user_id", ASCENDING), ("key", ASCENDING)],
        unique=True,
        partialFilterExpression={"key": {"$type": "string"}},
    )
    db.activity.create_index([("created_at", ASCENDING)])