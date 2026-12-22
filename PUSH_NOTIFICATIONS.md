# Push notifications

The Android app subscribes to the Firebase Cloud Messaging topic `all_users` after launch. The data repository sends notifications to that topic when new JSON files are added under `data/ratings/` or `data/rating_weekly/`. A manually dispatched workflow refreshes `data/weekly_calendar.json` and sends today's schedule.

## GitHub Actions setup

1. Enable the Firebase Cloud Messaging API for the Firebase project.
2. Create a Firebase service-account key in Firebase project settings.
3. Add the entire service-account JSON as the `FIREBASE_SERVICE_ACCOUNT_JSON` Actions secret in `ugurbuga/turkish-tv-tracker`.

Do not commit the service-account key or put it in the Android app. The Android app's `google-services.json` is separate and is used only for client-side Firebase configuration.

The `Firebase Push Notifications` workflow only notifies about newly added rating JSON files; ordinary commits do not generate notifications. The manually run scraper workflow sends rating notifications for rating files it adds, because commits made with the default GitHub Actions token do not trigger another push workflow. The `Daily Series Notification` workflow has no GitHub schedule; an external cron service can dispatch it and it lists today's series one per line with its channel and status.

## Triggering the daily schedule from cron-job.org

1. Create a fine-grained GitHub personal access token for `ugurbuga/turkish-tv-tracker` with **Actions: Read and write** permission.
2. In cron-job.org, create a daily job with the desired time and timezone. Configure it to send a `POST` request to:
   `https://api.github.com/repos/ugurbuga/turkish-tv-tracker/actions/workflows/daily-series-notification.yml/dispatches`
3. Add these request headers:
   - `Accept: application/vnd.github+json`
   - `Authorization: Bearer <YOUR_GITHUB_TOKEN>`
   - `X-GitHub-Api-Version: 2022-11-28`
   - `Content-Type: application/json`
4. Set the request body to `{"ref":"main"}`.

Store the GitHub token in cron-job.org's secret/header configuration; do not add it to this repository. The Firebase service-account JSON remains configured as the `FIREBASE_SERVICE_ACCOUNT_JSON` repository secret.

## Notification data

FCM data messages identify the destination using these string keys:

- `daily_rating: "true"` — open the daily ratings screen.
- `weekly_rating: "true"` — open the weekly ratings screen.
- `daily_series: "true"` and `date: "YYYY-MM-DD"` — open the schedule for that date.

The Android app's FCM handler maps these data keys to the corresponding ratings or schedule screen.

## Platform coverage

This integration configures Android notifications. Android 13 and later require the user to grant notification permission. iOS notifications still require Firebase configuration and APNs credentials in the iOS app.
