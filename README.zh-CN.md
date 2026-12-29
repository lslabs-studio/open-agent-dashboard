# OpenAgent Dashboard

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md)

用 [Dashboard Skill](skills/dashboard/SKILL.md) 和电脑上的 AI 助手，把表格或指定来源的数据做成一页 HTML。程序会读取日期和币种、比较前后两期，并标出缺少数据的日期。生成的仪表盘可以离线查看。

[离线试用表格](docs/try/index.html#zh-CN) · [开始使用](#开始使用) · [25 份数据源配置](skills/dashboard/sources) · [可选的常驻版](docs/SERVER.zh-CN.md)

![用示例数据展示销售额和客流趋势](screenshots/today-zh-CN.png)

## 开始使用

**只想看一张表？** 在 GitHub 的 [index.html](docs/try/index.html#zh-CN) 点击 **Download raw file**，用浏览器打开下载的文件，粘贴带列名、日期和数字的表格。生成的是一份静态快照，无需安装 Python、登录 AI 账号或上传数据。

**交给 AI 助手。** 如果电脑上的 Claude Code 或 Codex 可以运行 Python 3.9 及以上版本，把这句话发给它。

```text
读 https://github.com/lslabs-studio/open-agent-dashboard，用 Dashboard Skill 比较最近 7 个已结束的自然日与前 7 天的销售额。先向我要表格，并列出两段日期。
```

**先看示例。** 在解压后的项目目录运行以下命令，终端会输出示例页的路径。示例使用虚构数据，只需要 Python 标准库。有些系统的命令是 `python3`。这条命令只会生成独立预览页，`read` 不会列出示例。

```sh
python skills/dashboard/scripts/oad.py example shop --lang zh-CN --no-open
```

## 能接什么

| 数据源 | 需要核对的内容 |
| --- | --- |
| CSV、XLSX、开放分享的 Google 表格 | 核对日期顺序、单位和第一笔合计。公开链接可能让其他人读到表格。 |
| GitHub 星标数、软件包下载量、公开视频等 | 可读取的内容和历史长度取决于平台。网站检查只确认能否访问，无法获取访客人数。 |
| Stripe、Plausible、Cloudflare 等账号 | 在原平台只授予必要的读取权限，脚本无法逐项验证密钥权限。Stripe 请按币种分别添加，例如 `currency=USD`。 |
| Google Analytics、Search Console | [服务账号连接](skills/dashboard/references/google.md)还需在运行 Skill 的 Python 环境安装 `cryptography`。 |
| 助手已有的连接器或导出文件 | [传入每日数据](skills/dashboard/references/other-ways.md)，之后仍需由助手或数据源提供新数据。 |

[25 份数据源配置](skills/dashboard/sources)定义了数据格式，离线测试无法保证每个平台都能实时连接。请用原始数据核对第一笔数字。刷卡收入如果已计入总营收，分开看就好。仪表盘比较每日指标，逐笔查账仍要保留原文件。

## 文件与账号权限

仪表盘默认保存在 `~/Dashboards`，工作数据保存在 `~/.open-agent-dashboard/skill`。HTML 包含实际数据，分享图片前也请先检查。助手读到的数字可能会留在聊天记录里。

通过剪贴板传递密钥，就不用把它粘贴到对话里。以同一账号运行的程序仍可能读取文件和剪贴板，只在可信的环境使用。Windows 使用 DPAPI，macOS 使用钥匙串，Linux 需要可用的 Secret Service 和 `secret-tool`。保护机制不可用时，Skill 默认拒绝保存。非 Windows 系统明确设置 `OAD_KEYS=file` 后，可改存为仅当前账号可读的**未加密文件**。

定时更新需要你同意，且电脑开着才能运行。给 Skill 下 `schedule --off` 可停用。页面内置简体中文、繁体中文、英语和日语。

## 安装与参与

**版本说明** · 这份代码的 Skill 1.0.1 与常驻版 0.6.1 都是未发布候选版。下方插件市场命令读取公开版本。要试这次修改，请用本地文件。

在 Claude Code 可以从项目的插件目录安装。

```text
/plugin marketplace add lslabs-studio/open-agent-dashboard
/plugin install open-agent-dashboard@lslabs
```

手动安装时，将 [skills/dashboard](skills/dashboard) 复制到助手的本地 skills 文件夹。运行 `python scripts/pack_skill.py OpenAgentDashboard-Skill.zip` 可单独打包插件，省去常驻服务、截图、图库封面和字体。

[常驻版](docs/SERVER.zh-CN.md)另有网页设置向导、SQLite、MCP 桥接程序及 Python 3.11 以上版本的依赖包。从根目录安装 Python 项目会安装这一版。它有自己的数据源与定时任务。私人助手集成仍在实验阶段，目前仅用模拟回复测试。

[安全与备份](SECURITY.md) · [贡献数据源配置](CONTRIBUTING.md) · [验收记录](docs/VALIDATION.md) · [MIT](LICENSE) · [字体许可](docs/FONTS.txt) · [LS-Labs](https://lslabs.tw/zh-cn/tools/#open-title)
