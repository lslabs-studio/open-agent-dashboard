# Google Search Console and Google Analytics

Start with a connector or export. Use a saved credential only when the person wants this computer to refresh the data on its own. Check `guide search-console` or `guide analytics` before creating a key.

## 1. You already have a connector

If an authorized tool in this session can read Search Console or Analytics, read the available days by date and use `feed` (see [other-ways.md](other-ways.md)). The skill needs no separate key.

## 2. A download, when a picture of the last months is enough

- **Search Console**: Performance, set the date range, Export (top right), Download CSV. The zip holds `Dates.csv`. Add it with `csv file=.../Dates.csv --metrics c1,c2 --label c1="Clicks"`.
- **Analytics**: Reports, Engagement, Overview or any report by date, Share, Download file, CSV. Remove the comment lines on top if it is not understood.

Tell them it will not update by itself. They would download it again.

## 3. Existing application-default credentials

If the person already uses `gcloud`, ask whether they have an application-default credential authorized for the requested API. The skill accepts a Google `authorized_user` JSON file. This token can carry broader grants than the dashboard needs. Never change a shared login or assume a successful read proves the token's limits.

With permission, use `connect search-console --file <path>` or `connect analytics --file <path>`. Check `~/.config/gcloud/application_default_credentials.json`, or `%APPDATA%\gcloud\application_default_credentials.json` on Windows. Pass the file path without reading its contents into the conversation. Check that the relevant API is enabled on the intended project and that the account has read access. If access is blocked, use an export.

## 4. A robot account ("service account")

A dedicated identity can be limited to one site or property. Confirm that the organization permits downloaded keys and invitations before creating anything. If sharing fails, use a connector or export.

Only this route requires an extra Python package. Use a persistent virtual environment, activate it, then run `python -m pip install "cryptography>=44"`. Run `oad.py` with that same Python for `connect`, `refresh` and `schedule`. With uv, use `uv venv` and `uv pip install "cryptography>=44"` and run the virtual environment's Python directly. Keep that environment on disk. If an older job points at a different Python, ask before scheduling it again.

1. Choose a Google Cloud project approved for this use. Get approval before creating a project, enabling services or using quota.
2. Open https://console.cloud.google.com/apis/library/searchconsole.googleapis.com and press Enable. For Analytics also enable https://console.cloud.google.com/apis/library/analyticsdata.googleapis.com and https://console.cloud.google.com/apis/library/analyticsadmin.googleapis.com
3. Open https://console.cloud.google.com/iam-admin/serviceaccounts , Create service account, name it `dashboard`, Done. It needs no roles.
4. Open it, Keys, Add key, Create new key, JSON. A file downloads. Company accounts often block this step.
5. Have the person invite the service account email on the intended site or property. Use Restricted in Search Console or Viewer on the individual Analytics property. Avoid broader account roles.
6. Run `connect search-console --file <path>` or `connect analytics --file <path>`. Check the storage confirmation before deciding with them what to do with the download. The file contains a private key. Do not share it.
7. Use `choices search-console` or `choices analytics` to find the intended property. Compare an actual day with the provider. Check dates and reporting delays before drawing conclusions.

Search Console and Analytics share one Google credential per `--account` name. Use a different name for each if they should stay separate. Forgetting one shared credential affects both. To revoke a service account key, delete it in Google Cloud and remove unnecessary site access.

## What was tested

Offline tests generate a temporary RSA key, verify the signed Google token request and parse simulated responses. They do not verify access to a live Google account, project permissions or quotas. See Google's [service account guide](https://developers.google.com/identity/protocols/oauth2/service-account) for the token exchange.
