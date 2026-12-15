from datetime import UTC, datetime
from types import SimpleNamespace
from unittest import TestCase
from zoneinfo import ZoneInfo

from overdue import deadline, reconcile

ZONE = ZoneInfo("Europe/London")
NOW = datetime(2026, 1, 5, 11, tzinfo=UTC)


class DeadlineTests(TestCase):
    def test_due_by_this_minute(self):
        rows = [
            {"dueDate": "2026-01-05T11:00:00Z"},
            {"startDate": "2026-01-05T10:00:00Z", "dueDate": "2026-01-05T11:10:00Z"},
            {"startDate": "2026-01-04T10:00:00Z"},
            {"tags": ["overdue"]},
            {"tags": ["overdue"], "dueDate": "2026-01-05T11:01:00Z"},
        ]
        self.assertEqual(reconcile(SimpleNamespace(apply=False), rows, NOW, ZONE, 20), (2, 2))

    def test_one_day_both_storage_shapes(self):
        for end in ("05", "06"):
            row = {"startDate": "2026-01-05T00:00:00Z", "isAllDay": True,
                   "dueDate": f"2026-01-{end}T00:00:00Z"}
            self.assertEqual(deadline(row, ZONE, 20), NOW.replace(hour=20))

    def test_date_only_can_arrive_without_flag(self):
        task = {"dueDate": "2026-01-05T00:00:00Z", "isAllDay": False}
        self.assertEqual(deadline(task, ZONE, 18), NOW.replace(hour=18))

    def test_multi_day_end_in_task_zone(self):
        row = {"startDate": "2026-01-03T00:00:00+0100", "dueDate": "2026-01-06T00:00:00+0100",
               "isAllDay": True, "timeZone": "Europe/Paris"}
        self.assertEqual(deadline(row, ZONE, 20), NOW.replace(hour=20))
