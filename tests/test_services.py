"""Run:  python -m unittest discover -s tests -v   (from the project folder)"""
import unittest
from datetime import date, datetime, timedelta, timezone

from backend import security, services as sv
from tests.fake_mongo import FakeDB

UTC = timezone.utc
now = lambda: datetime.now(UTC)


class Base(unittest.TestCase):
    def setUp(self):
        self.db = FakeDB()
        h = security.hash_password
        self.admin = sv.create_user(self.db, h, "Admin", "a@x.com", "secret1", "admin")
        self.t1 = sv.create_user(self.db, h, "Teacher One", "t1@x.com", "secret1", "teacher")
        self.t2 = sv.create_user(self.db, h, "Teacher Two", "t2@x.com", "secret1", "teacher")
        self.s1 = sv.create_user(self.db, h, "Asha", "s1@x.com", "secret1", "student", 1, "R1")
        self.s2 = sv.create_user(self.db, h, "Ravi", "s2@x.com", "secret1", "student", 1, "R2")
        self.s3 = sv.create_user(self.db, h, "Meera", "s3@x.com", "secret1", "student", 2, "R3")
        self.math = {"_id": "math", "name": "Maths", "semester": 1, "teacher_id": self.t1["_id"]}
        self.phys = {"_id": "phys", "name": "Physics", "semester": 1, "teacher_id": self.t2["_id"]}
        self.sem2 = {"_id": "sem2", "name": "Chem", "semester": 2, "teacher_id": self.t1["_id"]}
        for s in (self.math, self.phys, self.sem2):
            self.db.subjects.insert_one(dict(s))

    def make_assignment(self, hours=48, subject="math", title="HW1"):
        return sv.create_assignment(self.db, self.t1, subject, title, "do it", now() + timedelta(hours=hours), 10)


class TestAccounts(Base):
    def test_password_and_token(self):
        h = security.hash_password("pw12345")
        self.assertTrue(security.verify_password("pw12345", h))
        self.assertFalse(security.verify_password("nope", h))
        tok = security.create_token(self.s1)
        self.assertEqual(security.decode_token(tok)["sub"], self.s1["_id"])

    def test_duplicate_email_and_validation(self):
        with self.assertRaises(sv.ServiceError):
            sv.create_user(self.db, security.hash_password, "X", "S1@x.com", "secret1", "student", 1)
        with self.assertRaises(sv.ServiceError):
            sv.create_user(self.db, security.hash_password, "X", "n@x.com", "123", "student", 1)

    def test_teacher_cannot_touch_other_teachers_subject(self):
        with self.assertRaises(sv.ServiceError) as c:
            sv.create_assignment(self.db, self.t1, "phys", "Nope", "", now() + timedelta(days=1), 10)
        self.assertEqual(c.exception.status, 403)


class TestAssignments(Base):
    def test_create_notifies_only_that_semester(self):
        a = self.make_assignment()
        self.assertEqual(self.db.notifications.count_documents({"user_id": self.s1["_id"]}), 1)
        self.assertEqual(self.db.notifications.count_documents({"user_id": self.s3["_id"]}), 0)
        self.assertEqual(len(sv.student_assignments(self.db, self.s1)), 1)
        self.assertEqual(len(sv.student_assignments(self.db, self.s3)), 0)
        self.assertEqual(a["status"], "open")

    def test_deadline_must_be_future(self):
        with self.assertRaises(sv.ServiceError):
            self.make_assignment(hours=-1)

    def test_status_pending_overdue_submitted_late_missed(self):
        a = self.make_assignment(hours=48)
        st = lambda s: sv.student_assignments(self.db, s)[0]
        self.assertEqual(st(self.s1)["state"], "pending")
        # time passes: deadline moved into the past directly
        self.db.assignments.update_one({"_id": a["id"]}, {"$set": {"due_at": now() - timedelta(hours=1)}})
        self.assertEqual(st(self.s1)["state"], "overdue")
        self.assertEqual(st(self.s1)["priority"], "urgent")
        sv.submit_assignment(self.db, self.s1, a["id"], "late work")
        self.assertEqual(st(self.s1)["state"], "late")
        self.db.assignments.update_one({"_id": a["id"]}, {"$set": {"status": "closed"}})
        self.assertEqual(st(self.s2)["state"], "missed")
        with self.assertRaises(sv.ServiceError):
            sv.submit_assignment(self.db, self.s2, a["id"], "too late")

    def test_update_deadline_notifies_and_close(self):
        a = self.make_assignment()
        sv.update_assignment(self.db, self.t1, a["id"], {"due_at": now() + timedelta(days=5), "status": "closed"})
        titles = [n["title"] for n in self.db.notifications.find({"user_id": self.s1["_id"]})]
        self.assertIn("Deadline changed", titles)
        self.assertEqual(self.db.assignments.find_one({"_id": a["id"]})["status"], "closed")


class TestSubmissionsAndRewards(Base):
    def test_on_time_gives_points_and_badges_once(self):
        a = self.make_assignment(hours=72)
        r = sv.submit_assignment(self.db, self.s1, a["id"], "answer")
        self.assertTrue(r["on_time"])
        titles = {x["title"] for x in r["rewards"]}
        self.assertIn("First Step", titles)
        self.assertIn("Early Bird", titles)
        user = self.db.users.find_one({"_id": self.s1["_id"]})
        self.assertEqual(user["points"], 15 + 5 + 5)
        self.assertEqual(sv.pop_unseen_rewards(self.db, self.s1["_id"]), [])  # response already showed them

    def test_late_submission_has_no_reward(self):
        a = self.make_assignment()
        self.db.assignments.update_one({"_id": a["id"]}, {"$set": {"due_at": now() - timedelta(hours=2)}})
        r = sv.submit_assignment(self.db, self.s1, a["id"], "late")
        self.assertFalse(r["on_time"])
        self.assertEqual(r["rewards"], [])
        self.assertEqual(self.db.users.find_one({"_id": self.s1["_id"]}).get("points", 0), 0)

    def test_resubmission_keeps_history_and_no_double_points(self):
        a = self.make_assignment(hours=2)
        sv.submit_assignment(self.db, self.s1, a["id"], "v1")
        pts = self.db.users.find_one({"_id": self.s1["_id"]})["points"]
        r = sv.submit_assignment(self.db, self.s1, a["id"], "v2")
        self.assertEqual(len(r["submission"]["history"]), 2)
        self.assertEqual(r["submission"]["text"], "v2")
        self.assertEqual(self.db.users.find_one({"_id": self.s1["_id"]})["points"], pts)
        self.assertEqual(len(sv.student_history(self.db, self.s1)), 1)

    def test_validation_and_wrong_semester(self):
        a = self.make_assignment()
        with self.assertRaises(sv.ServiceError):
            sv.submit_assignment(self.db, self.s1, a["id"], "  ")
        with self.assertRaises(sv.ServiceError) as c:
            sv.submit_assignment(self.db, self.s3, a["id"], "x")
        self.assertEqual(c.exception.status, 403)

    def test_hat_trick_and_clean_sweep(self):
        ids = [self.make_assignment(hours=2, title="A%d" % i)["id"] for i in range(3)]
        out = [sv.submit_assignment(self.db, self.s1, i, "x") for i in ids]
        self.assertIn("Hat-trick", {x["title"] for x in out[2]["rewards"]})
        self.assertTrue(any(x["title"].startswith("Clean Sweep") for x in out[2]["rewards"]))

    def test_grading(self):
        a = self.make_assignment()
        s = sv.submit_assignment(self.db, self.s1, a["id"], "x")["submission"]
        with self.assertRaises(sv.ServiceError):
            sv.grade_submission(self.db, self.t1, s["id"], 99, "")
        with self.assertRaises(sv.ServiceError):
            sv.grade_submission(self.db, self.t2, s["id"], 5, "")   # not their subject
        g = sv.grade_submission(self.db, self.t1, s["id"], 8, "good")
        self.assertEqual(g["status"], "graded")
        with self.assertRaises(sv.ServiceError):
            sv.submit_assignment(self.db, self.s1, a["id"], "change")

    def test_teacher_sees_every_student_with_state(self):
        a = self.make_assignment()
        sv.submit_assignment(self.db, self.s1, a["id"], "x")
        data = sv.assignment_submissions(self.db, self.t1, a["id"])
        states = {r["name"]: r["state"] for r in data["rows"]}
        self.assertEqual(states, {"Asha": "submitted", "Ravi": "pending"})
        rows = sv.assignment_rows(self.db, [self.math])
        self.assertEqual((rows[0]["students"], rows[0]["submitted"], rows[0]["not_submitted"]), (2, 1, 1))


class TestAttendance(Base):
    def test_save_and_summary_and_low_alert(self):
        today = date.today().isoformat()
        sv.save_attendance(self.db, self.t1, "math", today, {self.s1["_id"]: True, self.s2["_id"]: False, self.s3["_id"]: True})
        summ = {r["subject_name"]: r for r in sv.attendance_summary(self.db, self.s1)}
        self.assertEqual(summ["Maths"]["percent"], 100.0)
        self.assertIsNone(summ["Physics"]["percent"])
        low = [n for n in self.db.notifications.find({"user_id": self.s2["_id"]}) if n["title"] == "Low attendance"]
        self.assertEqual(len(low), 1)
        self.assertEqual(self.db.attendance.count_documents({"subject_id": "math"}), 2)  # s3 is another semester
        sv.save_attendance(self.db, self.t1, "math", today, {self.s2["_id"]: True})     # edit, not duplicate
        self.assertEqual(self.db.attendance.count_documents({"subject_id": "math"}), 2)

    def test_future_date_and_bad_teacher(self):
        with self.assertRaises(sv.ServiceError):
            sv.save_attendance(self.db, self.t1, "math", (date.today() + timedelta(days=2)).isoformat(), {})
        with self.assertRaises(sv.ServiceError):
            sv.save_attendance(self.db, self.t2, "math", date.today().isoformat(), {})


class TestExamsAndLeaderboard(Base):
    def setUp(self):
        super().setUp()
        self.exam = sv.create_exam(self.db, self.t1, "math", "Mid-Term", "2030-01-10", "10:00", "12:00", "R101", 100)

    def test_leaderboard_hidden_until_declared(self):
        sv.save_marks(self.db, self.t1, self.exam["id"], {self.s1["_id"]: 90, self.s2["_id"]: 60})
        board = sv.subject_leaderboard(self.db, "math")
        self.assertFalse(board["declared"])
        self.assertEqual(board["rows"], [])
        exams = {e["id"]: e for e in sv.student_exams(self.db, self.s1)}
        self.assertIsNone(exams[self.exam["id"]]["marks"])          # marks hidden too

    def test_declare_ranks_rewards_notifications(self):
        sv.save_marks(self.db, self.t1, self.exam["id"], {self.s1["_id"]: 90, self.s2["_id"]: 90})
        with self.assertRaises(sv.ServiceError):
            sv.save_marks(self.db, self.t1, self.exam["id"], {self.s1["_id"]: 101})
        sv.declare_results(self.db, self.t1, self.exam["id"], True)
        board = sv.subject_leaderboard(self.db, "math")
        self.assertTrue(board["declared"])
        self.assertEqual([r["rank"] for r in board["rows"]], [1, 1])      # tie shares rank
        self.assertEqual(self.db.users.find_one({"_id": self.s1["_id"]})["points"], 80)
        self.assertEqual(len(sv.pop_unseen_rewards(self.db, self.s1["_id"])), 2)
        self.assertEqual(sv.student_exams(self.db, self.s1)[0]["marks"], 90.0)
        sv.declare_results(self.db, self.t1, self.exam["id"], True)       # no double reward
        self.assertEqual(self.db.users.find_one({"_id": self.s1["_id"]})["points"], 80)

    def test_cannot_declare_without_marks_and_semester_isolation(self):
        with self.assertRaises(sv.ServiceError):
            sv.declare_results(self.db, self.t1, self.exam["id"], True)
        self.assertEqual(sv.student_exams(self.db, self.s3), [])
        with self.assertRaises(sv.ServiceError):
            sv.save_marks(self.db, self.t2, self.exam["id"], {})


class TestAutomationAndAnnouncements(Base):
    def test_reminders_once_only_and_skip_submitted(self):
        a = self.make_assignment(hours=10)
        sv.submit_assignment(self.db, self.s2, a["id"], "done")
        first = sv.run_automation(self.db)
        again = sv.run_automation(self.db)
        self.assertEqual((first["reminders"], again["reminders"]), (1, 0))
        self.assertEqual(self.db.notifications.count_documents({"user_id": self.s2["_id"], "kind": "reminder"}), 0)

    def test_overdue_notice_and_far_deadline_ignored(self):
        near = self.make_assignment(hours=10, title="near")
        self.make_assignment(hours=200, title="far")
        self.db.assignments.update_one({"_id": near["id"]}, {"$set": {"due_at": now() - timedelta(hours=3)}})
        res = sv.run_automation(self.db)
        self.assertEqual((res["reminders"], res["overdue_notices"]), (0, 2))

    def test_announcement_targets(self):
        sv.post_announcement(self.db, self.t1, "Quiz", "Tomorrow quiz", "subject", subject_id="math")
        self.assertEqual(len(sv.announcements_for(self.db, self.s1)), 1)
        self.assertEqual(len(sv.announcements_for(self.db, self.s3)), 0)
        with self.assertRaises(sv.ServiceError):
            sv.post_announcement(self.db, self.t1, "All", "everyone", "all")
        sv.post_announcement(self.db, self.admin, "Holiday", "Campus closed", "all")
        self.assertEqual(len(sv.announcements_for(self.db, self.s3)), 1)


class TestDashboardsAndAdmin(Base):
    def test_dashboards_work_with_data(self):
        a = self.make_assignment(hours=30)
        sv.submit_assignment(self.db, self.s1, a["id"], "x")
        sv.save_attendance(self.db, self.t1, "math", date.today().isoformat(), {self.s1["_id"]: True})
        d = sv.student_dashboard(self.db, self.s1)
        self.assertEqual(d["counts"]["submitted"], 1)
        self.assertEqual(d["completion"], 100.0)
        self.assertEqual(d["attendance_percent"], 100.0)
        d2 = sv.student_dashboard(self.db, self.s2)
        self.assertEqual(d2["priorities"][0]["state"], "pending")
        t = sv.teacher_dashboard(self.db, self.t1)
        self.assertEqual(t["awaiting_grading"], 1)
        self.assertEqual(len(t["subjects"]), 2)
        ad = sv.admin_dashboard(self.db)
        self.assertEqual(ad["counts"]["students"], 3)
        self.assertEqual(ad["submission_mix"]["on_time"], 1)
        self.assertTrue(ad["activity"])
        p = sv.performance_report(self.db)
        self.assertEqual(len(p["students"]), 3)

    def test_delete_user_and_subject_cascade(self):
        a = self.make_assignment()
        sv.submit_assignment(self.db, self.s1, a["id"], "x")
        sv.delete_user(self.db, self.admin, self.s1["_id"])
        self.assertEqual(self.db.submissions.count_documents({}), 0)
        self.assertEqual(self.db.rewards.count_documents({}), 0)
        with self.assertRaises(sv.ServiceError):
            sv.delete_user(self.db, self.admin, self.admin["_id"])
        sv.delete_user(self.db, self.admin, self.t1["_id"])
        self.assertIsNone(self.db.subjects.find_one({"_id": "math"})["teacher_id"])
        sv.delete_subject(self.db, self.admin, "math")
        self.assertEqual(self.db.assignments.count_documents({}), 0)

    def test_clean_hides_password_hash(self):
        self.assertNotIn("password_hash", sv.clean(self.s1))
        self.assertEqual(sv.clean(self.s1)["id"], self.s1["_id"])


if __name__ == "__main__":
    unittest.main()