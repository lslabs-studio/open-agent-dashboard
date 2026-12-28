# Add a source yourself

A source is one JSON file. If a service has an API that answers with JSON, you can usually connect it in a few minutes, without code.

1. Read the service's **official** API documentation. Find the read-only key, the smallest permission, and the request that lists items with dates or returns daily numbers. Do not write one from memory.
2. Write the file and run `learn my-source.json`. It checks the format and says what the source may contact.
3. `guide`, `connect --copied`, then `add "Test" my-source --dry-run`. Compare with what the service shows. Fix, `learn` again, repeat.
4. Tell the person which address the key goes to before they copy it.

`learn` with the same id replaces the file. `learn --remove ID` takes it and its key away.

If someone else wrote the file, read it first. Is every host really that service? A wrong host would receive the key. The tool stops keys it recognises (Stripe, GitHub, Google and others) from going to a stranger, but it cannot recognise all of them.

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
  "params": {"store": {"ask": "Which store?", "example": "my-store", "pattern": "[a-z0-9-]+"}},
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
| `url`, `body` | `{name}` is filled from params, `lookups` or these: `start`, `today`, `yesterday` (YYYY-MM-DD), `start8`, `yesterday8` (YYYYMMDD), `start_ts` (Unix seconds), `start_utc`, `days`. `{repo\|path}` keeps slashes. A `body` is for GraphQL only: `{"query": "..."}`. |
| `rows` | Path to the list. `a.b.0.c` walks objects and lists. `""` when the answer is the list. |
| `columns` | `true` when `rows` holds parallel lists such as `{"time": [], "rain": []}`. |
| `day` | Path to the date in each row. `"now"` for a running total such as followers, with `at` for the path to the object. |
| `day_format` | `unix`, or `utcday` when the service already counted per day but adds a time. Usually not needed. |
| `events` | `true` when each row is one thing that happened. Days without any become a real 0. Leave it out when rows are already daily totals. |
| `where` | Keep rows with this value, or one of these values. |
| `values` | A path, or `path` with `op` (`sum`, `count`), `minus` (another path), `times` (a factor). `money` names the currency path and converts cents. Add `"minor": false` if amounts are not in cents. |
| `currency` | Path to the currency. Only the most common one is added up; the rest is reported. |
| `next` | More pages. `{"style": "cursor", "param", "path"}`, or `last` instead of `path` for the id of the last row, with `while` for a has-more flag. `{"style": "page", "param", "size", "first"}`. `{"style": "url", "path"}`. Lists must be newest first. |
| `list` | A ranking: `{"title", "name": path, "value": path, "metric"}`. |

**Metrics**: `kind` is `sum`, `level` (latest) or `avg`. `good` is `up`, `down` or `none`. `unit` is optional, `currency:USD` for money. `weight` names a metric for a weighted average.

**The rest**: `called` names it on the page, so two stores can be told apart. `lookups` turn a name into an id before the request: `[{"url", "save": {"id": "result.0.id"}, "missing": "message"}]`. `choices` lists what a key can see: `{"param", "url", "rows", "value", "label"}`. `test` is a cheap request for `connect`. `delay` is how many days the service needs to finish counting. `days` limits the first read (default 60). `headers` adds fixed headers.

Limits: https only, listed hosts only, no redirects with a key, GET only except GraphQL queries. Signed requests, OAuth sign-in and XML do not fit; use `feed` or an export for those.

If it works, offer to send it to the project as a pull request to `skills/dashboard/sources/`. Remove anything personal first. The next person then only has to say its name.
