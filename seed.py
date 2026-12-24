"""
Optional demo data so every dashboard has something to show.

    python seed.py          add demo data (safe to run twice)
    python seed.py --reset  wipe the CampusFlow database first, then add demo data
"""
import sys
from datetime import date, timedelta

from backend import bootstrap, security, services as sv
from backend.database import ensure_indexes, get_db, ping

DEMO_PASSWORD = "demo123"


def main():
    try:
        ping()
    except Exception as exc:
        raise SystemExit("Cannot connect to MongoDB: %s\nStart MongoDB or fix MONGO_URI in .env" % exc)
    db = get_db()
    if "--reset" in sys.argv:
        for name in db.list_collection_names():
            db[name].drop()
        print("Database cleared.")
    ensure_indexes(db)
    bootstrap.ensure_admin(db)
    if db.users.find_one({"email": "priya@campusflow.com"}):
        print("Demo data already exists. Use --reset to rebuild it.")
        return
    h = security.hash_password
    admin = db.users.find_one({"role": "admin"})
    priya = sv.create_user(db, h, "Dr. Priya Nair", "priya@campusflow.com", DEMO_PASSWORD, "teacher")
    arjun = sv.create_user(db, h, "Prof. Arjun Mehta", "arjun@campusflow.com", DEMO_PASSWORD, "teacher")
    kavya = sv.create_user(db, h, "Ms. Kavya Rao", "kavya@campusflow.com", DEMO_PASSWORD, "teacher")
    names = ["Asha Patil", "Rohan Deshmukh", "Sneha Kulkarni", "Vikram Joshi", "Isha Shah", "Kabir Singh"]
    students = [sv.create_user(db, h, n, n.split()[0].lower() + "@campusflow.com", DEMO_PASSWORD, "student", 1,
                               "MCA%03d" % (i + 1)) for i, n in enumerate(names)]
    other = sv.create_user(db, h, "Neha Iyer", "neha@campusflow.com", DEMO_PASSWORD, "student", 2, "MCA101")

    def subject(name, code, sem, teacher):
        doc = {"_id": sv.new_id(), "name": name, "code": code, "semester": sem,
               "teacher_id": teacher["_id"], "created_at": sv.utcnow()}
        db.subjects.insert_one(doc)
        return doc

    dbms = subject("Database Systems", "MCA101", 1, priya)
    algo = subject("Data Structures", "MCA102", 1, arjun)
    web = subject("Web Technologies", "MCA103", 1, kavya)
    subject("Machine Learning", "MCA201", 2, priya)

    now = sv.utcnow()
    def assignment(subj, title, desc, delta_hours, marks=20):
        doc = {"_id": sv.new_id(), "subject_id": subj["_id"], "teacher_id": subj["teacher_id"], "title": title,
               "description": desc, "due_at": now + timedelta(hours=delta_hours), "max_marks": marks,
               "status": "open", "created_at": now - timedelta(days=6)}
        db.assignments.insert_one(doc)
        return doc

    a1 = assignment(dbms, "ER Diagram for a Library", "Design an ER diagram and convert it to tables.", -72)
    a2 = assignment(dbms, "SQL Joins Worksheet", "Solve all 10 queries on the sample schema.", 20)
    a3 = assignment(algo, "Linked List Implementation", "Implement a doubly linked list in C or Python.", -30)
    a4 = assignment(algo, "Sorting Comparison Report", "Compare 4 sorting algorithms with timings.", 100)
    a5 = assignment(web, "Responsive Portfolio Page", "Build a responsive one-page portfolio using HTML and CSS.", 160)

    def submit(student, a, hours_after_creation, text):
        when = a["created_at"] + timedelta(hours=hours_after_creation)
        sv.submit_assignment(db, student, a["_id"], text, now=when)

    for s in students[:5]:
        submit(s, a1, 40, "ER diagram and relational schema attached in the notes.")
    submit(students[0], a3, 30, "Doubly linked list in Python with tests.")
    submit(students[1], a3, 30, "Linked list in C.")
    submit(students[2], a3, 24 * 5 + 20, "Submitted after the deadline.")   # late
    submit(students[0], a2, 100, "Queries 1 to 10 solved.")
    sub = db.submissions.find_one({"assignment_id": a1["_id"], "student_id": students[0]["_id"]})
    sv.grade_submission(db, priya, sub["_id"], 18, "Clear diagram. Add cardinality labels next time.")
    sv.pop_unseen_rewards(db, students[0]["_id"])
    for s in students:                                         # let the demo student see a pop-up on first login
        db.rewards.update_many({"student_id": s["_id"]}, {"$set": {"seen": True}})
    db.rewards.update_many({"student_id": students[0]["_id"], "key": "badge:hat_trick"}, {"$set": {"seen": False}})

    for back in range(8, 0, -1):                               # attendance for the last 8 class days
        day = (date.today() - timedelta(days=back)).isoformat()
        for subj, teacher in ((dbms, priya), (algo, arjun), (web, kavya)):
            rec = {s["_id"]: not ((i + back) % 5 == 0 and i in (3, 5)) for i, s in enumerate(students)}
            if back == 8 and subj is dbms:
                rec[students[3]["_id"]] = False
            sv.save_attendance(db, teacher, subj["_id"], day, rec)

    mid = sv.create_exam(db, priya, dbms["_id"], "Mid-Term", (date.today() - timedelta(days=3)).isoformat(),
                         "10:00", "12:00", "Hall A", 50)
    marks = [44, 39, 47, 28, 35, 41]
    sv.save_marks(db, priya, mid["id"], {s["_id"]: m for s, m in zip(students, marks)})
    sv.declare_results(db, priya, mid["id"], True)
    sv.create_exam(db, arjun, algo["_id"], "Mid-Term", (date.today() + timedelta(days=6)).isoformat(),
                   "14:00", "16:00", "Lab 2", 50)
    sv.create_exam(db, kavya, web["_id"], "Practical Exam", (date.today() + timedelta(days=9)).isoformat(),
                   "09:30", "12:30", "Lab 1", 50)
    sv.create_exam(db, priya, dbms["_id"], "End-Term", (date.today() + timedelta(days=30)).isoformat(),
                   "10:00", "13:00", "Hall A", 100)

    sv.post_announcement(db, admin, "Welcome to the new semester", "Timetables and assignments now appear "
                         "automatically in your dashboard. Check it daily.", "all")
    sv.post_announcement(db, priya, "SQL lab moved", "Thursday's SQL lab will be held in Lab 3.", "subject",
                         subject_id=dbms["_id"])
    sv.run_automation(db)
    print("\nDemo data ready. Logins (password for everyone except admin: %s)" % DEMO_PASSWORD)
    print("  Admin   admin@campusflow.com   (password from .env, default Admin@123)")
    print("  Teacher priya@campusflow.com | arjun@campusflow.com | kavya@campusflow.com")
    print("  Student asha@campusflow.com (and rohan, sneha, vikram, isha, kabir @campusflow.com)")


if __name__ == "__main__":
    main()