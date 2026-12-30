# Data and access

Run OpenAgent Dashboard on a trusted computer, preferably in a profile used by one person. Processes running as you can read your files, clipboard and environment. Your local assistant may have those permissions. A service bound to loopback still needs a trusted host. Keep private links, the dashboard database and exported HTML out of issue reports.

## Standalone skill

The [skill](skills/dashboard/SKILL.md) writes data under `~/.open-agent-dashboard/skill` and HTML under `~/Dashboards` unless configured otherwise. The HTML contains your figures. Pasting a table into the local [try page](docs/try/index.html) runs the calculation in the browser. Connecting a remote source sends its request to that provider. Information shared with your assistant may also reach its provider.

Use a narrowly scoped key. The clipboard workflow avoids typing it into a message. A clipboard manager may retain a copy. Windows stores keys with DPAPI, macOS uses Keychain and Linux needs an unlocked Secret Service with `secret-tool`. If no protected store is available, prefer a local export. On macOS and Linux, `OAD_KEYS=file` explicitly permits unencrypted files restricted to your account. An older file key needs that setting or removal and reconnection through the skill. Check scheduled jobs also use the intended environment.

## Local server

The [optional server](docs/SERVER.md) is a single-owner application on `127.0.0.1`. Do not expose its port to other machines. Admin access through the CLI and MCP bridge can manage dashboards. A private viewer link grants read access, and a setup link can authorize changes. Keep both private. Exported data, notifications and SQLite history are readable files.

The server encrypts stored source credentials using a local Fernet key. For a new profile, the admin token, vault key and any Google client entered through the wizard have separate randomly named key files. Windows protects their contents with DPAPI. On macOS and Linux these files are **unencrypted**, with mode `0600` in a private directory (`0700`). Protect backups and use device encryption.

| Server data | Where new keys go |
| --- | --- |
| Default `~/.open-agent-dashboard` or legacy `~/.lslabs-relay` | `~/.open-agent-dashboard-keys` |
| A custom `OPEN_AGENT_DASHBOARD_HOME` | Its `private` subdirectory, so a copy of this profile includes the key files |
| Any profile with `OPEN_AGENT_DASHBOARD_KEY_HOME` set | The private directory you specify. Set it for the CLI, MCP bridge and service before first use. |

Stop the service before backing up. Preserve the whole data directory including `*.ref` files, and separately secure the corresponding key directory. Restore both before restarting. A missing referenced key prevents access. Windows recovery also depends on your original DPAPI account and computer. A copied database alone does not restore saved credentials.

Older installations can still have **plaintext** `admin.token`, `vault.key` and `settings.env` in the data directory. Upgrading keeps those files intact. To retire them, prepare a fresh profile, connect the sources again, verify the data, stop the old service and revoke the old credentials at each provider. Decide separately how to retain or dispose of old history and backups. Process environment variables take priority over manual `settings.env` entries, followed by the wizard’s Google client.

## Experimental integrations

Review the scope and any external cost before connecting an account. Google Analytics and Search Console use distinct read scopes. Gmail can read the entire mailbox and send as you. A Gmail app password has broad account access. An authorized agent may use paid quota or deliver reports to Drive, GitHub or Telegram. Removing a dashboard does not cancel jobs or revoke access at another provider. Check those services separately. See [Google setup](docs/GOOGLE.md), [agent permissions](docs/PERSONAL-AGENTS.md) and [what has been tested](docs/VALIDATION.md).

To report a security concern, request a private contact from the maintainers without posting personal data, credentials or technical details publicly.
