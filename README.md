# aGosu Overdue tagger

At 11:00, I want my TickTick list to include the unfinished task due at 10:30 and leave out the one due at 14:00. This script keeps that view up to date with one tag, `overdue`.

A simple filter for that tag in TickTick shows everything due by now, including tasks due earlier today, and hides anything scheduled for later.

## Setup

Use Python 3.11 or newer. If your system lacks IANA time zones, run `python -m pip install tzdata`. Get a [TickTick Open API OAuth token](https://developer.ticktick.com/docs#/openapi) with `tasks:read` and `tasks:write`. Set `TICKTICK_ACCESS_TOKEN` in your environment. Keep the token out of files and command history.

```sh
python -m unittest
python overdue.py --list-projects
python overdue.py --project LIST_ID --zone Europe/London
```

Replace the example list ID and zone with your own. Repeat `--project` for each list you want to manage. The tests use fixtures and need no token. The preview reads TickTick and prints counts. Add `--apply` to enable writes. Start with a test list and use one instance at a time.

## How it works

Create a TickTick filter for open tasks tagged `overdue`. Schedule the command with `--apply` every few minutes to keep it current.

- A task counts at its due time, or at its start if it has no end.
- A date without a time counts at 20:00 on the last day. Set `--all-day-hour 18` for 18:00. A lone local midnight also counts as date-only.
- Moving a deadline into the future or clearing the date removes `overdue` at the next run.

The script owns that tag on open tasks in the selected lists. It rechecks each change, preserves other tags and verifies the result. It leaves notes, completed tasks and schedules alone.
