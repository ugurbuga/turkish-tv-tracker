# Push notifications

The Android app subscribes to the Firebase Cloud Messaging topic `all_users` after launch. The data repository sends notifications to that topic when new JSON files are added under `data/ratings/` or `data/rating_weekly/`.

## GitHub Actions setup

1. Enable the Firebase Cloud Messaging API for the Firebase project.
2. Create a Firebase service-account key in Firebase project settings.
3. Add the entire service-account JSON as the `FIREBASE_SERVICE_ACCOUNT_JSON` Actions secret in `ugurbuga/turkish-tv-tracker`.

Do not commit the service-account key or put it in the Android app. The Android app's `google-services.json` is separate and is used only for client-side Firebase configuration.

The `Firebase Push Notifications` workflow sends a notification for newly added rating JSON files and temporarily sends one notification for every pushed commit. Remove its `Send temporary notification for every commit` step when that behavior is no longer wanted. The manually run scraper workflow also sends a notification after its own successful data commit, because commits made with the default GitHub Actions token do not trigger another push workflow.

## Platform coverage

This integration configures Android notifications. Android 13 and later require the user to grant notification permission. iOS notifications still require Firebase configuration and APNs credentials in the iOS app.
