"""Small client for a single TickTick account. No writes unless --apply is set."""

import argparse
from datetime import UTC, datetime, time, timedelta
from http.client import HTTPSConnection
import json
import os
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
        raise ValueError("Invalid project or task ID")
    return value


class TickTick:
    def __init__(self, token, *, apply=False):
        self.token = token
        self.apply = apply

    def request(self, path, body=None):
        if body is not None and not self.apply:
            raise RuntimeError("Writes disabled")
        conn = HTTPSConnection("api.ticktick.com", timeout=15)
        try:
            conn.request(
                "GET" if body is None else "POST", "/open/v1" + path,
                None if body is None else json.dumps(body),
                {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
            )
            response = conn.getresponse()
            raw = response.read()
            if response.status // 100 != 2:
                raise RuntimeError(f"TickTick returned HTTP {response.status}")
            return json.loads(raw) if raw else None
        finally:
            conn.close()

    def tasks(self, projects):
        results = []
        seen = set()
        for project in projects:
            data = self.request(f"/project/{identifier(project)}/data")
            if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
                raise RuntimeError("Incomplete project snapshot")
            for task in data["tasks"]:
                key = identifier(task["id"])
                if task.get("projectId") != project or key in seen:
                    raise RuntimeError("List membership changed. Run again with a fresh snapshot.")
                seen.add(key)
                if active(task):
                    results.append(task)
        return results

    def read(self, task):
        project, key = identifier(task["projectId"]), identifier(task["id"])
        current = self.request(f"/project/{project}/task/{key}")
        if (not current or current.get("projectId") != project
                or current.get("id") != key or not active(current)):
            raise RuntimeError("Task moved or closed. Run again.")
        return current

    def update(self, task, **fields):
        key = identifier(task["id"])
        return self.request(f"/task/{key}", {
            "id": key, "projectId": identifier(task["projectId"]), **fields,
        })


def active(task):
    return task.get("status", 0) == 0 and task.get("kind") != "NOTE"


def parse(value):
    if not value:
        return None
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        raise ValueError("Expected a time zone offset in TickTick dates")
    return instant.astimezone(UTC)


def local(day, hour, zone):
    return datetime.combine(day, time(hour), zone).astimezone(UTC)


def schedule(task, zone):
    """UTC instants and, for date-only items, their inclusive calendar span."""
    start = parse(task.get("startDate"))
    end = parse(task.get("dueDate"))
    if not start and not end:
        return None
    start, end = start or end, end or start
    all_day = task.get("isAllDay")
    if all_day or (start == end and start.astimezone(zone).time() == time.min):
        # A one-day task may end at its own midnight or the following midnight.
        origin = ZoneInfo(task["timeZone"]) if all_day and task.get("timeZone") else zone
        a, b = start.astimezone(origin), end.astimezone(origin)
        first, last = a.date(), b.date()
        if end > start and b.time() == time.min:
            last -= timedelta(days=1)
        return start, end, (first, max(first, last))
    return start, end, None


def main(description, configure, run):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--list-projects", action="store_true", help="print list IDs and exit")
    parser.add_argument("--project", action="append", default=[], help="list ID, repeatable")
    parser.add_argument("--zone", help="local IANA time zone, e.g. Europe/London")
    parser.add_argument("--apply", action="store_true", help="enable writes to TickTick")
    configure(parser)
    args = parser.parse_args()
    token = os.environ.get("TICKTICK_ACCESS_TOKEN", "").strip()
    if not token:
        parser.error("Set TICKTICK_ACCESS_TOKEN")
    client = TickTick(token, apply=args.apply)
    try:
        if args.list_projects:
            for project in client.request("/project"):
                print(identifier(project["id"]), repr(project["name"]))
            return
        if not args.project or not args.zone:
            parser.error("Specify --project and --zone")
        args.project = list(dict.fromkeys(args.project))
        args.zone = ZoneInfo(args.zone)
        run(client, args)
    except ZoneInfoNotFoundError:
        sys.exit("Unknown time zone. Check --zone and install tzdata if needed.")
    except (OSError, RuntimeError, TypeError, KeyError, ValueError) as error:
        # Never echo HTTP request bodies, tokens or task details in unattended logs.
        sys.exit(str(error) if isinstance(error, RuntimeError) else
                 f"{type(error).__name__}. Check your settings and TickTick before retrying.")


def set_tag(client, task, tag, wanted, unchanged):
    """Refresh first so another device's changes survive a tag update."""
    if (tag in (task.get("tags") or [])) == wanted:
        return 0
    if not client.apply:
        return 1
    current = client.read(task)
    if not unchanged(current):
        raise RuntimeError("The schedule changed. Re-run to recalculate.")
    tags = list(current.get("tags") or [])
    if (tag in tags) == wanted:
        return 0
    updated = tags + [tag] if wanted else [t for t in tags if t != tag]
    client.update(current, tags=updated)
    if (tag in (client.read(current).get("tags") or [])) != wanted:
        raise RuntimeError("TickTick did not confirm the tag update")
    return 1
