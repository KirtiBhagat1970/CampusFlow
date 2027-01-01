# Import required FastAPI modules
from fastapi import APIRouter, Depends, HTTPException

# Import configuration, security and service modules
from .. import config, security, services

# Import dependencies for current user and database connection
from ..deps import current_user, db_dep

# Import input schemas for login and signup
from ..schemas import LoginIn, SignupIn


# Create an API router for authentication
# All routes will start with /api/auth
router = APIRouter(prefix="/api/auth", tags=["auth"])


# Function to remove private information from user data
# It returns only publicly safe user details
def _public(user: dict) -> dict:
    return services.clean(user)


# -------------------- LOGIN API --------------------

# POST request to log in an existing user
@router.post("/login")
def login(body: LoginIn, db=Depends(db_dep)):

    # Find the user in the database using their email
    user = db.users.find_one({"email": body.email})

    # Check whether the user exists and the password is correct
    if not user or not security.verify_password(body.password, user["password_hash"]):

        # If details are incorrect, return error 401
        raise HTTPException(401, "Wrong email or password")

    # Check whether the selected login role matches the user's actual role
    if user["role"] != body.role:

         # If roles do not match, return error 403
        raise HTTPException(
            403,
            "This account is a %s account. Use the %s login."
            % (user["role"], user["role"])
        )

    # Check whether the user account is active
    if not user.get("active", True):

        # If account is deactivated, show an error
        raise HTTPException(
            403,
            "This account has been deactivated. Contact the admin."
        )

    # Store login activity in the database
    services.log_activity(db, user, "login")

    # Generate authentication token and return user details
    return {
        "token": security.create_token(user),
        "user": _public(user)
    }


# -------------------- SIGNUP API --------------------

# POST request to register a new student
@router.post("/signup")
def signup(body: SignupIn, db=Depends(db_dep)):

    # Check whether student registration is allowed
    if not config.ALLOW_STUDENT_SIGNUP:

        # If signup is disabled, return error 403
        raise HTTPException(
            403,
            "Student sign-up is turned off. Ask the admin to create your account."
        )

    # Create a new student account
    # Save name, email, password, semester and roll number
    # Password is converted into a secure hash before storage
    user = services.create_user(
        db,
        security.hash_password,
        body.name,
        body.email,
        body.password,
        "student",
        body.semester,
        body.roll_no
    )

    # Record student registration activity
    services.log_activity(db, user, "student_signup")

    # Generate authentication token and return student details
    return {
        "token": security.create_token(user),
        "user": _public(user)
    }


# -------------------- CURRENT USER API --------------------

# GET request to get details of the currently logged-in user
@router.get("/me")
def me(user: dict = Depends(current_user)):

    # Return only public user information
    return _public(user)


# -------------------- PUBLIC CONFIGURATION API --------------------

# GET request to check whether student signup is enabled or disabled
@router.get("/config")
def public_config():

    # Return signup permission to the frontend
    return {
        "allow_signup": config.ALLOW_STUDENT_SIGNUP
    }