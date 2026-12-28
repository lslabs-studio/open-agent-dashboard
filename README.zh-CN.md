<div align="center">

<img src="screenshots/logo.svg" height="64" width="64" alt="">

# OpenAgent Dashboard

**把一个链接丢给 AI，拿到一页你自己的数字。**

营业额、视频、网站访客，还有那张你记了好几年的表格。<br>Claude 或 Codex 会找到数据，陪你接好，再做成一页。

[![MIT 许可](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE) ![支持 Claude Code 与 Codex](https://img.shields.io/badge/works_with-Claude_Code_%C2%B7_Codex-2563eb) ![内置 25 种来源](https://img.shields.io/badge/sources-25_built_in-2563eb) ![零依赖](https://img.shields.io/badge/dependencies-0-2563eb)

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md)

[**在浏览器里试试**](https://lslabs-studio.github.io/open-agent-dashboard/try/#zh-CN) · [开始使用](#开始使用) · [能接什么](#能接什么) · [常见问题](#常见问题)

</div>

![一个页面，上面写着营收多了 16%、店面营业额少了 7.1%，每个数字都有一条走势线](screenshots/today-zh-CN.png)

## 开始使用

把这句话贴给 [Claude Code](https://claude.com/download) 或 [Codex](https://chatgpt.com/download)：

```text
读 https://github.com/lslabs-studio/open-agent-dashboard 并帮我设置好。
```

AI 会问你想看什么，帮你接好，然后打开页面。第一个真实数字一般一分钟内就到。

**还没有 Claude 或 Codex？** [在浏览器里贴一张表格](https://lslabs-studio.github.io/open-agent-dashboard/try/#zh-CN)，十秒就能看到哪些涨了、哪些跌了。不用注册，手机也能用。

## 为什么做这个

让 AI 做个仪表盘，你会拿到一页很漂亮的示例数据，末尾再来一句：“接下来填入你的 API key。”

哪一把 key？在哪个页面申请？权限勾哪个？大多数仪表盘就停在了这一步。

OpenAgent Dashboard 把剩下的活儿教给了你的 AI。

| 直接让 AI 做 | 有了 OpenAgent Dashboard |
| --- | --- |
| “请把 API key 填进 `.env`” | 打开对的页面，告诉你点哪个按钮 |
| 把全权限密钥贴进对话 | 只读密钥从剪贴板直接进系统的加密存储 |
| 示例数据 | 你自己的数字，还和来源一起核对过 |
| 对话一关就没了 | 一个文件，放在你电脑里，每天早上更新 |

## 用起来是这样

> **你：** 我开了个小咖啡店，每天营业额都记在表格里，在这儿
>
> **AI：** 页面弄好了。最近 7 天一共 ¥20,146，比前 7 天少了 14%。但客人只少了 4%，主要是每位花得少了，平均从 68 块左右降到 61 块。
>
> **你：** 我们刷卡用的 Stripe，能一起放进来不
>
> **AI：** 能，大概三分钟。要建一个“只能看”的密钥，像给人一张访客证，看得到每笔款，动不了钱。密钥出来以后只点“复制”，别贴到这里，跟我说一声，我从剪贴板取。
>
> **你：** 哎我五分钟后要开门了，说重点就行
>
> **AI：** 先去开门，Stripe 不急。等你有空了说一声“弄 Stripe”就行，三分钟的事。生意兴隆！

没有设置向导，也没有表单要填。你说，它做，用哪种语言都行。

## 想看什么直接说

| 你是 | 可以这样说 |
| --- | --- |
| 开店的 | `把 Stripe 收入和我的营业额表格放在同一页。` |
| 做视频的 | `每天早上让我看看最新的 YouTube 视频表现。` |
| 管网站的 | `让我看访客数，掉两成就提醒我。` |
| 写软件的 | `让我看项目的下载量、星标和访客。` |
| 要交周报的 | `用我的报表，对比这周和上周。` |
| 记录生活的 | `用我的体重和花销表格做一页。` |
| 准备出国的 | `让我看日元汇率和大阪的天气。` |

## 能接什么

AI 会先走最省事的那条路，所以大多数页面一把密钥都用不上。

| | |
| --- | --- |
| **不用登录** | YouTube 频道、任意网站、GitHub、npm、PyPI、Docker Hub、Hugging Face、App Store、Steam、维基百科、Bluesky、Hacker News、天气、汇率、加密货币 |
| **本来就在你电脑里** | Excel、CSV、Google 表格、你的 GitHub 项目访客、你的 Claude Code 与 Codex 用量 |
| **一把只读密钥** | Stripe、Gumroad、Plausible、Cloudflare、YouTube 订阅数 |
| **Google** | Search Console、Analytics |
| **你的 AI 已有的连接器** | Shopify、Notion、Etsy，以及它读得到的任何服务 |
| **有 API 的服务** | AI 会去读文档，[自己写出来源](skills/dashboard/references/new-source.md) |

表格照你平时的写法就能读：`12月28日`、`2026年12月28日`、`12/28（周一）`、`¥1,150`、`3万`、合并单元格，上面再写几行备注也没关系。

## 数字留在你手里

- **一个文件，在你的电脑里。** 没有账号、服务器和追踪。
- **只读不写。** Stripe 的全权限密钥会直接被挡下。
- **AI 看不到密钥。** 它只知道连没连上。
- **每把密钥只有一个去处。** 属于哪个服务，就只发到哪里。

大约 2,900 行纯 Python，零依赖。[每一行都摊开给你看](skills/dashboard/scripts)。

## 改成你想要的样子

接着跟它说就行：“加上我的邮件订阅”“每天早上更新”“业绩掉两成就提醒我”“放大给墙上的电视看”“做一份能打印的报告”。同一组数字也能换上不同的外观。

![同一组数字的九种外观](screenshots/views.png)

## 晒给朋友看

分享按钮会画一张图，看得到这周的起伏，看不到实际金额。图片附带一段文字，朋友贴给自己的 AI，就能用他的数字做出同样的一页。

![只有百分比的分享图](screenshots/share-zh-CN.png)

## 安装成 skill

想在每个对话里都能用，就装上：

**Claude Code**

```
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

**Codex、Cursor 和其他 agent**

```
npx skills add lslabs-studio/open-agent-dashboard
```

## 常见问题

**要钱吗？** 免费，MIT 许可。它跑在你本来就在用的 Claude 或 ChatGPT 应用里。Codex 在 ChatGPT 免费版就有，Claude Code 从 Pro 版开始提供。

**会自己更新吗？** 说一声“每天早上 8 点更新”，电脑开着就会更新。

**支持哪些语言？** 用什么语言跟它聊都行。页面自带英文、繁体中文、简体中文和日文，其他语言由你的 AI 现场写好。

**Instagram、TikTok、X 呢？** 导出文件，或者让已经登录这些账号的 AI 助手帮你记成表格。[做法在这里](skills/dashboard/references/other-ways.md)。

**怎么移除？** 跟 AI 说“移除我的 dashboard”，你原来的文件都还在。

**能跑在服务器上吗？** 有[常驻版](docs/SERVER.zh-CN.md)，带设置页面，也能把活儿交给 Muse、Dots 和 Grok Bot。

## 一起来做

一个新来源就是一个小小的 JSON 文件。[写一个](skills/dashboard/references/new-source.md)，或者[告诉我们你缺哪个](https://github.com/lslabs-studio/open-agent-dashboard/issues/new?template=source.yml)。其他说明在 [CONTRIBUTING.md](CONTRIBUTING.md)。

[MIT](LICENSE) · 由 [LS-Labs](https://lslabs.tw/en/tools/#open-title) 制作 · AI agent 请从 [AGENTS.md](AGENTS.md) 开始 · [字体许可](docs/FONTS.txt)
