"""FastAPI dependencies: who is calling, and are they allowed?"""
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import security
from .database import get_db

_bearer = HTTPBearer(auto_error=False)


def db_dep():
    return get_db()


def current_user(creds: HTTPAuthorizationCredentials = Depends(_bearer), db=Depends(db_dep)) -> dict:
    if creds is None:
        raise HTTPException(status_code=401, detail="Please log in")
    try:
        payload = security.decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Your session has expired. Please log in again")
    user = db.users.find_one({"_id": payload["sub"]})
    if not user or not user.get("active", True):
        raise HTTPException(status_code=401, detail="This account is not available")
    if user["role"] != payload.get("role"):
        raise HTTPException(status_code=401, detail="Please log in again")
    return user


def require_role(*roles: str):
    def checker(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to do this")
        return user
    return checker


student_only = require_role("student")
teacher_only = require_role("teacher")
admin_only = require_role("admin")
teacher_or_admin = require_role("teacher", "admin")