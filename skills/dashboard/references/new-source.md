# Add a source yourself

A custom source is one JSON file describing a supported read request. Start by checking the service's terms, API limits and required permissions.

1. Read the service's **official** API documentation. Find the read-only key, the smallest permission, and the request that lists items with dates or returns daily numbers. Do not write one from memory.
2. Write the file and run `learn my-source.json`. It checks the format and says what the source may contact.
3. Run `guide my-source` and explain the actual destination and key permissions before the person copies anything.
4. For an authorized key use `connect my-source --copied`. Then run `add "Test" my-source --dry-run` with the required settings. This contacts the provider. Compare the days and units with the service before saving.

`learn` with the same id replaces the file. To remove a source, first remove it from dashboards and use `forget --source ID --account NAME` for any named accounts. Then `learn --remove ID` removes the recipe and checks the selected store for its default key. Revoke unused access at the provider.

Read any third-party file before using it. Confirm the listed hosts, headers, paths and queries with the provider. Never store a key inside a recipe. The tool checks the recipe and some recognizable key prefixes. It cannot prove who owns a host, what an API operation does or that the user's grants are read-only.

```json
{
  "id": "acme",
  "name": "Acme",
  "about": "Orders and income from Acme",
  "called": "{store}",
  "words": ["acme", "orders"],
  "effort": "key",
  "minutes": 3,
  "hosts": ["api.acme.com"],
  "auth": {
    "type": "key",
    "header": "Authorization: Bearer {key}",
    "pattern": "acme_[A-Za-z0-9]{20,}",
    "looks_like": "acme_ followed by letters and numbers",
    "open": "https://acme.com/settings/api",
    "steps": ["Press New key.", "Tick only Orders: read.", "Press Copy."],
    "can": "see orders",
    "cannot": "change or refund orders",
    "revoke": "https://acme.com/settings/api"
  },
  "params": {
    "store": {"ask": "Which store?", "example": "my-store", "pattern": "[a-z0-9-]+"},
    "currency": {"ask": "Which currency?", "example": "USD", "pattern": "[A-Z]{3}"}
  },
  "metrics": {
    "revenue": {"label": "Revenue", "kind": "sum", "good": "up"},
    "orders": {"label": "Orders", "kind": "sum", "good": "up"}
  },
  "requests": [{
    "url": "https://api.acme.com/v1/orders?store={store}&since={start}",
    "rows": "data.orders",
    "day": "created_at",
    "events": true,
    "where": {"status": ["paid", "shipped"]},
    "currency": "currency",
    "values": {
      "revenue": {"path": "total", "op": "sum", "money": "currency"},
      "orders": {"op": "count"}
    },
    "next": {"style": "cursor", "param": "after", "path": "next_cursor"}
  }],
  "docs": "https://acme.com/docs/orders"
}
```

**Requests**

| Field | Meaning |
| --- | --- |
| `url`, `body` | `{name}` comes from params, `lookups` or `start`, `today`, `yesterday` (YYYY-MM-DD), `start8`, `yesterday8` (YYYYMMDD), `start_ts` (Unix seconds), `start_utc`, `days`. `{repo\|path}` keeps slashes. For custom POST use GraphQL reads. Keep `query` literal and put substitutions in `variables`. |
| `rows` | Path to the list. `a.b.0.c` walks objects and lists. `""` when the answer is the list. |
| `columns` | `true` when `rows` holds parallel lists such as `{"time": [], "rain": []}`. |
| `day` | Path to the date in each row. `"now"` for a running total such as followers, with `at` for the path to the object. |
| `day_format` | `unix`, or `utcday` when the service already counted per day but adds a time. Usually not needed. |
| `events` | `true` when each row is one thing that happened. Days without any become a real 0. Leave it out when rows are already daily totals. |
| `where` | Keep rows with this value, or one of these values. |
| `values` | A path, or `path` with `op` (`sum`, `count`), `minus` (another path), `times` (a factor). `money` names the currency path and converts cents. Add `"minor": false` if amounts are not in cents. |
| `currency` | Path to a three-letter payment currency. Use a `currency` parameter and add each currency separately. Mixed currencies without a selection stop the read. No conversion is performed. |
| `next` | More pages. `{"style": "cursor", "param", "path"}`, or `last` instead of `path` for the id of the last row, with `while` for a has-more flag. `{"style": "page", "param", "size", "first"}`. `{"style": "url", "path"}`. Lists must be newest first. |
| `list` | A ranking: `{"title", "name": path, "value": path, "metric"}`. |

**Metrics**: `kind` is `sum`, `level` (latest) or `avg`. `good` is `up`, `down` or `none`. `unit` is optional, `currency:USD` for money. `weight` names a metric for a weighted average.

**The rest**: `called` names it on the page, so two stores can be told apart. `lookups` turn a name into an id before the request: `[{"url", "save": {"id": "result.0.id"}, "missing": "message"}]`. `choices` lists what a key can see: `{"param", "url", "rows", "value", "label"}`. `test` is a cheap request for `connect`. `delay` is how many days the service needs to finish counting. `days` limits the first read (default 60). `headers` adds fixed headers.

Use exact public DNS names on HTTPS port 443. Custom requests never follow redirects. A `next` URL must also use a listed host. Custom recipes support GET and GraphQL query POSTs. Signed requests, OAuth sign-in and XML need `feed` or an export.

If it works, offer to send it to the project as a pull request to `skills/dashboard/sources/`. Remove anything personal first. The next person then only has to say its name.
