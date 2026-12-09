import unittest

from followups import select
from model import PlanError


class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.task = {
            "id": "task-1",
            "status": "pending",
            "due_at": "2026-12-10",
            "timezone": "Asia/Shanghai",
            "priority": {"quadrant": "important_urgent"},
        }
        self.agenda = {
            "status": "ok", "complete": True, "snapshot": "fixture",
            "from": "2026-12-03", "to": "2026-12-12",
            "as_of": "2026-12-10T23:59:00+08:00", "items": [self.task],
        }

    def check(self, **options):
        return select(self.agenda, "Asia/Shanghai", "self_app", **options)["items"]

    def test_date_deadline_and_deduplication(self):
        upcoming, = self.check()
        self.assertEqual(upcoming["kind"], "upcoming")
        self.assertEqual(self.check(acknowledged=[upcoming["key"]]), [])
        self.agenda["as_of"] = "2026-12-11T00:00:00+08:00"
        overdue, = self.check()
        self.assertEqual(overdue["kind"], "overdue")
        self.assertNotEqual(overdue["key"], upcoming["key"])

    def test_edit_recomputes_and_terminal_tasks_disappear(self):
        original, = self.check()
        self.task["due_at"] = "2026-12-11"
        moved, = self.check(acknowledged=[original["key"]])
        self.assertNotEqual(moved["key"], original["key"])
        for status in ("completed", "cancelled", "paused", "skipped"):
            self.task["status"] = status
            self.assertEqual(self.check(), [])

    def test_feedback_suppresses_evening_check(self):
        self.task.update(due_at=None, time_window={"date": "2026-12-10"})
        reminder, = self.check(evening=True)
        self.assertEqual(reminder["kind"], "missing_progress")
        self.assertEqual(self.check(evening=True, feedback_ids=["task-1"]), [])
        self.assertEqual(self.check(), [])

    def test_incomplete_window_is_an_error(self):
        self.agenda["from"] = "2026-12-04"
        with self.assertRaises(PlanError):
            self.check()
