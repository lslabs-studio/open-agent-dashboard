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

The dashboard cannot refresh this feed by itself. Send new rows when needed. If the person's authorized assistant supports scheduled tasks, ask before setting one up. It should read the intended day's numbers through the connector, run `<python> <full path>/oad.py feed "My shop" "Shopify" <file>` and report any missing data.

## Another assistant keeps a sheet: Muse, Grok, Dots and others

If another authorized assistant can read those accounts and update a sheet, the dashboard can read the resulting file without requiring a second account login.

1. Make a Google Sheet, or a CSV in a folder that syncs to this computer, with a header such as `Date,Views,Followers`.
2. Give the person this text for their assistant, with the names filled in:

   > Every day at 7:00, look up yesterday's [views and followers] for my [Instagram] account. Add one row to [sheet name] with the date as YYYY-MM-DD and the numbers in the columns Date, Views, Followers. If you cannot see a number, leave the cell empty. Never estimate.

3. After its first row, `add "My channels" csv file=<sheet link or path> --name Instagram`. Compare that row with the app before trusting it.

A sheet can only be read by link if it is shared with "Anyone with the link". Tell them that. A synced CSV file avoids it. Whether an assistant can see a number and write on a schedule depends on their plan and region, so try it once before promising.

## Shopify, Etsy, Instagram and others without a simple key

- **Shopify**. Use a connector or export orders to CSV. Check the column names and use `csv file=... date="Created at" columns=Total` if they match. A downloaded export needs to be replaced for future updates.
- **Instagram, Facebook, TikTok, X, LinkedIn**. Check which insights the account can access. Use an assistant with a sheet as above or the app's own export.
- **Banks**: only ever a downloaded CSV. Never ask for a bank login.
