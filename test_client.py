from unittest import TestCase
from unittest.mock import patch
from ticktick import TickTick


class ClientTests(TestCase):
    def test_preview_blocks_writes(self):
        with patch("ticktick.HTTPSConnection") as conn:
            with self.assertRaises(RuntimeError):
                TickTick("test").update({"id": "test", "projectId": "p"}, tags=["new"])
            conn.assert_not_called()

    def test_fail_closed_on_incomplete_snapshot(self):
        for result in (None, {}, {"tasks": [{"id": "test", "projectId": "other"}]}):
            with patch.object(TickTick, "request", return_value=result):
                with self.assertRaises(RuntimeError):
                    TickTick("test").tasks(["p"])

    def test_no_notes_or_closed_items(self):
        tasks = [
            {"id": "first", "projectId": "p", "status": 2},
            {"id": "second", "projectId": "p", "kind": "NOTE"},
            {"id": "third", "projectId": "p"},
        ]
        with patch.object(TickTick, "request", return_value={"tasks": tasks}):
            self.assertEqual(TickTick("test").tasks(["p"]), [tasks[-1]])


class TagTests(TestCase):
    def test_merge_fresh_tags_and_leave_other_fields_out(self):
        from ticktick import set_tag
        row = {"id": "task", "projectId": "list", "title": "Title"}
        fresh = dict(row, tags=["personal"])
        checked = dict(row, tags=["personal", "target"])
        with patch.object(TickTick, "request", side_effect=[fresh, None, checked]) as request:
            set_tag(TickTick("test", apply=True), row, "target", True, lambda _: True)
            self.assertEqual(request.call_args_list[1].args, ("/task/task", {
                "id": "task", "projectId": "list", "tags": ["personal", "target"]
            }))

    def test_no_write_on_schedule_change(self):
        from ticktick import set_tag
        row = {"id": "task", "projectId": "list"}
        with patch.object(TickTick, "request", return_value=row) as request:
            with self.assertRaises(RuntimeError):
                set_tag(TickTick("test", apply=True), row, "target", True, lambda _: False)
            request.assert_called_once_with("/project/list/task/task")
