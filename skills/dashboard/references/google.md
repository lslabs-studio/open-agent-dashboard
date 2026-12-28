# Google Search Console and Google Analytics

Google makes this harder than it should be. Take the first route that fits. Do not start with route 4.

## 1. You already have a connector

If a tool in this session can read Search Console or Analytics, read the last 60 days by date and use `feed` (see [other-ways.md](other-ways.md)). No key, done in a minute.

## 2. A download, when a picture of the last months is enough

- **Search Console**: Performance, set the date range, Export (top right), Download CSV. The zip holds `Dates.csv`. Add it with `csv file=.../Dates.csv --metrics c1,c2 --label c1="Clicks"`.
- **Analytics**: Reports, Engagement, Overview or any report by date, Share, Download file, CSV. Remove the comment lines on top if it is not understood.

Tell them it will not update by itself. They would download it again.

## 3. `gcloud` is installed (`start` tells you)

They sign in with their own Google account, so nobody has to be invited.

```
gcloud auth application-default login --scopes=openid,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/webmasters.readonly,https://www.googleapis.com/auth/analytics.readonly
```

- Ask first: this replaces an existing application-default sign-in that other programs on this computer may use.
- Google may show "This app is blocked" for these permissions. Then this route needs `--client-id-file` with their own OAuth client, or use route 4.
- It also needs a project with the APIs switched on: `gcloud services enable searchconsole.googleapis.com analyticsdata.googleapis.com analyticsadmin.googleapis.com --project PROJECT`, then `gcloud auth application-default set-quota-project PROJECT`.
- Then `connect search-console --file <path>`. The path is `~/.config/gcloud/application_default_credentials.json`, on Windows `%APPDATA%\gcloud\application_default_credentials.json`. The file also works for `analytics`.

## 4. A robot account ("service account")

A Google identity for the program only. It can see just the sites that invite it. About ten minutes.

**Check first that the invitation works.** Since late 2026 people report that Search Console and Analytics answer "Email not found" for new robot accounts, and Google has not explained it. If that happens, do not let them repeat it. Go back to route 1 or 2.

1. Open https://console.cloud.google.com/projectcreate , any name, Create.
2. Open https://console.cloud.google.com/apis/library/searchconsole.googleapis.com and press Enable. For Analytics also enable https://console.cloud.google.com/apis/library/analyticsdata.googleapis.com and https://console.cloud.google.com/apis/library/analyticsadmin.googleapis.com
3. Open https://console.cloud.google.com/iam-admin/serviceaccounts , Create service account, name it `dashboard`, Done. It needs no roles.
4. Open it, Keys, Add key, Create new key, JSON. A file downloads. Company accounts often block this step.
5. Run `connect search-console --file <the file>`. It prints the robot's address. Then offer to delete the downloaded file, because the key is now stored safely.
6. They invite that address. **Search Console**: Settings, Users and permissions, Add user, permission Restricted. **Analytics**: Admin, Account access management, plus sign, Add users, role Viewer.
7. `choices search-console` and `choices analytics` list what it can see.

With `gcloud`, steps 1 to 4 are yours to run instead of theirs: `gcloud projects create`, `gcloud services enable`, `gcloud iam service-accounts create`, `gcloud iam service-accounts keys create`. Tell them what you are about to create and get a yes.

## Do not suggest

An OAuth app left in "Testing". Google ends its sign-in after 7 days, so the dashboard would stop every week.

## What was tested

Signing and reading were tested against simulated answers, not a real Google account. If something differs, trust what Google shows and please open an issue.
