# Numbers without a key

## You read them yourself: `feed`

Use this when you have a connector, an MCP tool or a signed-in browser for the service, or when the person reads numbers out to you or shows a screenshot.

```
feed "My shop" "Shopify" rows.json --lang en
```

```json
{
  "metrics": {
    "orders": {"label": "Orders", "kind": "sum"},
    "revenue": {"label": "Revenue", "kind": "sum", "unit": "currency:USD"}
  },
  "rows": [
    {"day": "2026-12-01", "orders": 5, "revenue": 212.5},
    {"day": "2026-12-02", "orders": 0, "revenue": 0}
  ]
}
```

- `kind`: `sum` adds days up, `level` keeps the latest, `avg` averages. `good`: `up`, `down` or `none`, which decides red and green.
- Use daily numbers, 14 days or more if you can, so there is something to compare.
- Leave out what you do not know. Write 0 only when the source says zero. Never fill gaps with guesses.
- Copy numbers exactly. Read a few back to the person to confirm, above all from a screenshot.
- Sending the same day again corrects it. Older days stay.

Only you can fetch these again. For daily updates, offer to create a scheduled task in your own app (Claude Code and Codex both have them) with a prompt like: "Read yesterday's Shopify orders and revenue with the Shopify connector, then run `<python> <full path>/oad.py feed "My shop" "Shopify" <file>` with them. If the numbers cannot be read, stop and say so."

## Another assistant keeps a sheet: Muse, Grok, Dots and others

These assistants can often see accounts you cannot, such as Instagram or X, because the person is signed in there. No key has to change hands. The assistant keeps a sheet, and the dashboard reads it.

1. Make a Google Sheet, or a CSV in a folder that syncs to this computer, with a header such as `Date,Views,Followers`.
2. Give the person this text for their assistant, with the names filled in:

   > Every day at 7:00, look up yesterday's [views and followers] for my [Instagram] account. Add one row to [sheet name] with the date as YYYY-MM-DD and the numbers in the columns Date, Views, Followers. If you cannot see a number, leave the cell empty. Never estimate.

3. After its first row, `add "My channels" csv file=<sheet link or path> --name Instagram`. Compare that row with the app before trusting it.

A sheet can only be read by link if it is shared with "Anyone with the link". Tell them that. A synced CSV file avoids it. Whether an assistant can see a number and write on a schedule depends on their plan and region, so try it once before promising.

## Shopify, Etsy, Instagram and others without a simple key

- **Shopify** no longer hands out a key that can be copied. Use a Shopify connector if you have one. Otherwise: Orders, Export, CSV, then `csv file=... date="Created at" columns=Total`. It does not update by itself.
- **Instagram, Facebook, TikTok, X, LinkedIn** need a developer account to read insights. Use an assistant with a sheet as above, or the app's own export.
- **Banks**: only ever a downloaded CSV. Never ask for a bank login.
