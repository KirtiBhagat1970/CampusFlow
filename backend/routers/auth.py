from fastapi import APIRouter, Depends, HTTPException

from .. import config, security, services
from ..deps import current_user, db_dep
from ..schemas import LoginIn, SignupIn

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _public(user: dict) -> dict:
    return services.clean(user)


@router.post("/login")
def login(body: LoginIn, db=Depends(db_dep)):
    user = db.users.find_one({"email": body.email})
    if not user or not security.verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Wrong email or password")
    if user["role"] != body.role:
        raise HTTPException(403, "This account is a %s account. Use the %s login." % (user["role"], user["role"]))
    if not user.get("active", True):
        raise HTTPException(403, "This account has been deactivated. Contact the admin.")
    services.log_activity(db, user, "login")
    return {"token": security.create_token(user), "user": _public(user)}


@router.post("/signup")
def signup(body: SignupIn, db=Depends(db_dep)):
    if not config.ALLOW_STUDENT_SIGNUP:
        raise HTTPException(403, "Student sign-up is turned off. Ask the admin to create your account.")
    user = services.create_user(db, security.hash_password, body.name, body.email, body.password,
                                "student", body.semester, body.roll_no)
    services.log_activity(db, user, "student_signup")
    return {"token": security.create_token(user), "user": _public(user)}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return _public(user)


@router.get("/config")
def public_config():
    return {"allow_signup": config.ALLOW_STUDENT_SIGNUP}