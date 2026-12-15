"""Mark open tasks that are due as of this minute."""

from datetime import UTC, datetime
from ticktick import local, main, schedule, set_tag


def deadline(task, zone, hour):
    window = schedule(task, zone)
    if not window:
        return None
    _, end, days = window
    return local(days[1], hour, zone) if days else end


def reconcile(client, tasks, now, zone, hour):
    additions = removals = 0

    def due(row):
        when = deadline(row, zone, hour)
        return when is not None and when <= now

    for task in tasks:
        wanted = due(task)
        changed = set_tag(client, task, "overdue", wanted, lambda row: due(row) == wanted)
        if wanted:
            additions += changed
        else:
            removals += changed
    return additions, removals


def configure(parser):
    parser.add_argument("--all-day-hour", type=int, default=20, choices=range(24),
                        help="hour to count a date-only item as due (default 20)")


def run(client, args):
    rows = client.tasks(args.project)
    added, removed = reconcile(client, rows, datetime.now(UTC), args.zone, args.all_day_hour)
    print("Applied" if client.apply else "Preview", f"· +{added} / -{removed} overdue")


if __name__ == "__main__":
    main(__doc__, configure, run)
