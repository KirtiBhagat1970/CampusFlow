"""Start CampusFlow:  python run.py   ->   http://127.0.0.1:8000"""
import uvicorn

if __name__ == "__main__":
    # reload_dirs keeps the dev server from restarting when files are uploaded
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True, reload_dirs=["backend"])
