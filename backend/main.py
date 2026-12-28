"""CampusFlow – FastAPI application entry point.  Run:  python run.py"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import bootstrap, config, services
from .database import ensure_indexes, get_db, ping
from .routers import admin, auth, common, student, teacher


async def _automation_loop():
    db = get_db()
    while True:
        try:
            await asyncio.to_thread(services.run_automation, db)
        except Exception as exc:                      # never let the loop die
            print("Automation error:", exc)
        await asyncio.sleep(config.AUTOMATION_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        ping()
    except Exception as exc:
        raise SystemExit(
            "\n\nCannot connect to MongoDB at %s\n%s\n"
            "Start MongoDB (or set MONGO_URI in .env to a MongoDB Atlas link) and run again.\n" % (config.MONGO_URI, exc))
    db = get_db()
    ensure_indexes(db)
    bootstrap.ensure_admin(db)
    config.UPLOAD_DIR.mkdir(exist_ok=True)
    task = asyncio.create_task(_automation_loop())
    yield
    task.cancel()


app = FastAPI(title="CampusFlow", version="1.0.0", lifespan=lifespan)


@app.exception_handler(services.ServiceError)
async def service_error_handler(request: Request, exc: services.ServiceError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


@app.get("/api/health")
def health():
    ping()
    return {"status": "ok", "database": config.MONGO_DB}


for module in (auth, common, student, teacher, admin):
    app.include_router(module.router)

from fastapi.responses import RedirectResponse

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return RedirectResponse("/img/logo.svg")
# The website itself (HTML/CSS/JS) is served from /frontend
app.mount("/", StaticFiles(directory=str(config.FRONTEND_DIR), html=True), name="frontend")