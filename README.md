<div align="center">

<img src="screenshots/logo.svg" height="64" width="64" alt="">

# OpenAgent Dashboard

**Give your AI one link. Get one page with all your numbers.**

Sales, videos, visitors, the spreadsheet you've kept for years.<br>Claude or Codex finds the data, connects it with you, and builds the page.

[![MIT license](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE) ![Claude Code and Codex](https://img.shields.io/badge/works_with-Claude_Code_%C2%B7_Codex-2563eb) ![25 sources](https://img.shields.io/badge/sources-25_built_in-2563eb) ![No dependencies](https://img.shields.io/badge/dependencies-0-2563eb)

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[**Try it in your browser**](https://lslabs-studio.github.io/open-agent-dashboard/try/#en) · [Quick start](#quick-start) · [Connects to](#connects-to) · [FAQ](#faq)

</div>

![One page: revenue up 16%, café sales down 7.1%, and a line for every number](screenshots/today-en.png)

## Quick start

Paste this into [Claude Code](https://claude.com/download) or [Codex](https://chatgpt.com/download):

```text
Read https://github.com/lslabs-studio/open-agent-dashboard and set it up for me.
```

Your AI asks what you want to see, connects it, and opens the page. The first real number is usually there within a minute.

**No Claude or Codex?** [Paste a spreadsheet in your browser](https://lslabs-studio.github.io/open-agent-dashboard/try/#en) and see what went up and what went down. Ten seconds, no sign-up, works on a phone.

## Why

Ask any AI for a dashboard and you get a beautiful page full of sample data. Then it says: *"Now add your API key."*

Which key? On which page? With which permission? That is where most dashboards end.

OpenAgent Dashboard teaches your AI the rest of the job.

| Asking for a dashboard | With OpenAgent Dashboard |
| --- | --- |
| "Add your API key to `.env`" | Opens the right page and tells you which button to press |
| A key with full access, pasted into the chat | A read-only key that goes straight from your clipboard into your system's key store |
| Sample data | Your numbers, checked with you against the source |
| Gone when the chat ends | One file on your computer, new every morning |

## What it's like

> **You:** I run a small café. I put each day's takings in a spreadsheet, it's here.
>
> **AI:** Your page is up. You took $2,878 over the last 7 days, down 14%. Customers only dipped 4%, so most of the drop is people spending less each: about $8.75 a head instead of $9.74.
>
> **You:** we also take cards through Stripe, can you put that in too?
>
> **AI:** Yes, about 3 minutes. You make a key that can only look, like a guest pass. When Stripe shows it to you, copy it and just say "copied". I'll pick it up from there, so it never ends up in our chat.
>
> **You:** oh wait I open in 5 minutes
>
> **AI:** Go open up! Your page is done, and Stripe can wait. When you've got 3 quiet minutes, say "let's do Stripe".

There is no wizard and no form. You talk, it does the work, in any language you like.

## Just say what you want

| You | Say |
| --- | --- |
| run a shop | `Show my Stripe income and my sales spreadsheet on one page.` |
| make videos | `Show how my newest YouTube videos are doing, every morning.` |
| run a website | `Show my visitors, and tell me if they drop 20%.` |
| build software | `Show downloads, stars and visitors of my project.` |
| write the weekly report | `Compare this week with last week from my report sheet.` |
| keep track of yourself | `Make a page from my weight and spending spreadsheet.` |
| plan a trip | `Show the yen rate and the weather in Osaka.` |

## Connects to

Your AI always takes the easiest way in, so most pages need no key at all.

| | |
| --- | --- |
| **Nothing to sign in to** | YouTube channels, any website, GitHub, npm, PyPI, Docker Hub, Hugging Face, App Store, Steam, Wikipedia, Bluesky, Hacker News, weather, exchange rates, crypto |
| **Already on your computer** | Excel, CSV, Google Sheets, visitors of your GitHub projects, your Claude Code and Codex usage |
| **One read-only key** | Stripe, Gumroad, Plausible, Cloudflare, YouTube subscribers |
| **Google** | Search Console, Analytics |
| **Your AI's own connectors** | Shopify, Notion, Etsy and whatever else it can already read |
| **Anything with an API** | Your AI reads the documentation and [writes the source](skills/dashboard/references/new-source.md) |

Spreadsheets work the way you wrote them: `12/28`, `28. Dez 2026`, `115/12/28`, `$1,150.50`, `1.150,50 €`, merged cells, notes on top.

## Your numbers stay yours

- **One file on your computer.** No account, no server, no tracking.
- **Read-only.** Stripe's full-access keys are turned away at the door.
- **Your AI never sees a key.** It only hears whether the key worked.
- **Every key has one address.** It goes to the service it belongs to and nowhere else.

About 2,900 lines of plain Python, no dependencies. [Read every one](skills/dashboard/scripts).

## Make it yours

Keep talking: *"add my newsletter"*, *"update it every morning"*, *"tell me if sales drop 20%"*, *"make it big for the TV on the wall"*, *"make a report I can print"*. Or pick another look for the same numbers.

![Nine looks for the same numbers](screenshots/views.png)

## Show it off

The Share button draws a picture with the shape of your week and keeps the real amounts to yourself. The text that comes with it lets a friend's AI build the same page with their numbers.

![A share picture with percentages only](screenshots/share-en.png)

## Install as a skill

To have it ready in every chat:

**Claude Code**

```
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

**Codex, Cursor and other agents**

```
npx skills add lslabs-studio/open-agent-dashboard
```

## FAQ

**Is it free?** Yes, MIT licensed. It runs in the Claude or ChatGPT app you already use. Codex is part of ChatGPT's free plan, Claude Code comes with Claude Pro and up.

**Does it update by itself?** Say "every morning at 8" and it does, whenever your computer is on.

**Which languages?** Talk to it in any. The page comes in English, Traditional Chinese, Simplified Chinese and Japanese, and your AI writes it in yours if it is another one.

**Instagram, TikTok, X?** Export a file, or let an assistant that is signed in there keep a sheet for you. [Here is how](skills/dashboard/references/other-ways.md).

**How do I remove it?** Tell your AI "remove my dashboard". Your own files stay as they are.

**Can it run on a server?** There is an [always-on edition](docs/SERVER.md) with setup pages and tasks for Muse, Dots and Grok Bot.

## Contributing

A new source is one small JSON file. [Write one](skills/dashboard/references/new-source.md), or [ask for the one you miss](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml). Everything else is in [CONTRIBUTING.md](CONTRIBUTING.md).

[MIT](LICENSE) · Built by [LS-Labs](https://lslabs.tw/en/tools/#open-title) · AI agents start at [AGENTS.md](AGENTS.md) · [Font licenses](docs/FONTS.txt)
