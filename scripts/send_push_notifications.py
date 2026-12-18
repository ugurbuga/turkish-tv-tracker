import argparse
import json
import os
import subprocess
from pathlib import Path


TOPIC = "all_users"
COMMIT_NOTIFICATION = (
    "Turkish TV Tracker güncellendi",
    "Uygulama verilerinde yeni bir güncelleme var.",
)
RATING_NOTIFICATIONS = (
    (
        "data/ratings/",
        "Yeni günlük reytingler",
        "Yeni günlük reyting verileri yayınlandı.",
    ),
    (
        "data/rating_weekly/",
        "Yeni haftalık reytingler",
        "Yeni haftalık reyting verileri yayınlandı.",
    ),
)


def notifications_for_commits(commits, mode):
    notifications = []

    if mode in ("ratings", "both"):
        added_paths = {
            path
            for commit in commits
            for path in commit.get("added", [])
        }
        for directory, title, body in RATING_NOTIFICATIONS:
            if any(
                path.startswith(directory) and path.endswith(".json")
                for path in added_paths
            ):
                notifications.append((title, body))

    if mode in ("every-commit", "both"):
        notifications.extend(COMMIT_NOTIFICATION for _ in commits)

    return notifications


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

    for title, body in notifications:
        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            topic=TOPIC,
        )
        message_id = messaging.send(message)
        print(f"Firebase push sent: {message_id}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("ratings", "every-commit", "both"),
        required=True,
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--event", help="Path to a GitHub push event JSON file.")
    source.add_argument("--commit", help="Git commit to inspect in the current repository.")
    args = parser.parse_args()

    if args.commit:
        commits = [{"added": added_paths_for_commit(args.commit)}]
    else:
        commits = read_event_commits(args.event)

    notifications = notifications_for_commits(commits, args.mode)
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
