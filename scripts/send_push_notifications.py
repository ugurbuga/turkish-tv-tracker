import argparse
import json
import os
import subprocess
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo


TOPIC = "all_users"
ROOT = Path(__file__).resolve().parent.parent
WEEKLY_CALENDAR_FILE = ROOT / "data" / "weekly_calendar.json"
ISTANBUL_TIMEZONE = ZoneInfo("Europe/Istanbul")
RATING_NOTIFICATIONS = (
    (
        "data/ratings/",
        "Yeni günlük reytingler",
        "Yeni günlük reyting verileri yayınlandı.",
        "daily_rating",
    ),
    (
        "data/rating_weekly/",
        "Yeni haftalık reytingler",
        "Yeni haftalık reyting verileri yayınlandı.",
        "weekly_rating",
    ),
)


def notifications_for_commits(commits):
    notifications = []
    added_paths = {
        path
        for commit in commits
        for path in commit.get("added", [])
    }
    for directory, title, body, data_key in RATING_NOTIFICATIONS:
        if any(
            path.startswith(directory) and path.endswith(".json")
            for path in added_paths
        ):
            notifications.append({
                "title": title,
                "body": body,
                "data": {data_key: "true"},
            })

    return notifications


def daily_series_notification(calendar, today: date):
    if (
        not isinstance(calendar, dict)
        or not isinstance(calendar.get("series"), list)
    ):
        raise ValueError("weekly_calendar.json must contain a series list.")

    todays_series = []
    for item in calendar["series"]:
        if not isinstance(item, dict):
            raise ValueError("weekly_calendar.json contains an invalid series entry.")
        if item.get("date") != today.isoformat():
            continue
        if item.get("time") != "20:00":
            continue

        name = item.get("name")
        channel = item.get("channel")
        status = item.get("status")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Today's calendar entry is missing its name.")
        if not isinstance(channel, str) or not channel.strip():
            raise ValueError(
                f"Today's calendar entry for {name} is missing its channel."
            )
        if status is not None and not isinstance(status, str):
            raise ValueError(f"Today's calendar entry for {name} has an invalid status.")

        status_text = (
            status.strip()
            if status and status.strip()
            else "Durum belirtilmedi"
        )
        todays_series.append(
            f"{name.strip()} | {channel.strip()} | {status_text}"
        )

    if not todays_series:
        return None

    return {
        "title": "Bugünün Dizi Takvimi",
        "body": "\n".join(todays_series),
        "data": {
            "daily_series": "true",
            "weekly_calendar": "true",
            "date": today.isoformat(),
        },
    }


def added_paths_for_commit(commit):
    result = subprocess.run(
        [
            "git",
            "diff-tree",
            "--no-commit-id",
            "--name-only",
            "--diff-filter=A",
            "--root",
            "-r",
            commit,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.splitlines()


def read_event_commits(event_path):
    with Path(event_path).open(encoding="utf-8") as event_file:
        event = json.load(event_file)

    commits = event.get("commits", [])
    if not isinstance(commits, list):
        raise ValueError("GitHub push event 'commits' field must be a list.")
    return commits


def send_notifications(notifications, service_account_json):
    import firebase_admin
    from firebase_admin import credentials, messaging

    credential = credentials.Certificate(json.loads(service_account_json))
    firebase_admin.initialize_app(credential)

    for notification in notifications:
        message = messaging.Message(
            notification=messaging.Notification(
                title=notification["title"],
                body=notification["body"],
            ),
            data=notification["data"],
            topic=TOPIC,
        )
        message_id = messaging.send(message)
        print(f"Firebase push sent: {message_id}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("ratings", "daily-series"),
        required=True,
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--event", help="Path to a GitHub push event JSON file.")
    source.add_argument("--commit", help="Git commit to inspect in the current repository.")
    args = parser.parse_args()

    if args.mode == "ratings":
        if not args.event and not args.commit:
            parser.error("--mode ratings requires either --event or --commit.")
        if args.commit:
            commits = [{"added": added_paths_for_commit(args.commit)}]
        else:
            commits = read_event_commits(args.event)
        notifications = notifications_for_commits(commits)
    else:
        if args.commit or args.event:
            parser.error("--event and --commit can only be used with --mode ratings.")
        today = datetime.now(ISTANBUL_TIMEZONE).date()
        calendar = json.loads(WEEKLY_CALENDAR_FILE.read_text(encoding="utf-8"))
        notification = daily_series_notification(calendar, today)
        notifications = [notification] if notification else []

    if not notifications:
        print("No matching push notifications.")
        return

    service_account_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not service_account_json:
        print(
            "::warning::FIREBASE_SERVICE_ACCOUNT_JSON is not configured; "
            "push notifications were not sent."
        )
        return

    send_notifications(notifications, service_account_json)


if __name__ == "__main__":
    main()
