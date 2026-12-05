# Stringers（什么值得做）— 独立 App 创业者的 AI Skill & MCP

<p align="center">
  <a href="https://stringers.io/styles/">
    <img src="brand/png/readme-hero.png" alt="Stringers：300+ 套 iOS UI 风格、100 个 60fps 动效、166 款引导与付费墙、App Store 过审预检、52 万 App MCP" width="100%">
  </a>
</p>

**300+ 套精选 iOS UI 设计系统（`DESIGN.md` + 模拟器演示屏）+ 100 个真机 60fps 的 SwiftUI 与 Expo 动效 + 166+ 款 iPhone 真机实采引导与付费墙（`FLOW.md`）+ 814 条真赚钱 App 常青推广视频（逐帧 `.md` 拆解 + 26 张打法灵感卡）+ 26 条规则的离线 App Store 拒审扫描器（`stringer-preflight`）+ 52 万 App 数据库与 15 工具 OAuth 2.1 MCP——六大板块均支持免登录立即可用。**

[English](README.md) · [中文文档](README.zh-CN.md) · [UI 风格库](https://stringers.io/styles/) · [移动端动效](https://stringers.io/motion/) · [引导与付费墙](https://stringers.io/flows/) · [视频推广](https://stringers.io/ads/) · [过审预检](https://stringers.io/preflight/) · [30 秒配置 MCP](https://stringers.io/start.html)

| | 移动端 UI 风格 | 移动端动效 | 引导与付费墙 | 视频推广 | 52 万 App 商业情报 | App Store 过审预检 |
|---|---|---|---|---|---|---|
| **给 AI 什么** | 300+ 套精选 iOS UI 设计系统（`DESIGN.md` + 每套 4 张模拟器演示屏 + 反 AI 味底线），支持 SwiftUI / Expo / RN | 100 个真机 60fps 动效，附可直接复制的源码：100 个都有 SwiftUI，其中 97 个另有 Expo | 166+ 款真机实采引导与付费墙，挂真实月入、广告、App Store 收费差评反噬率与纯客观 `FLOW.md` 索引 | 814 条连投 60–865 天、月入 ≥ $10K 的非游戏 App 常青广告，每条附逐帧 `.md` 拆解、原片 `.mp4` 与 26 张跨品类打法卡 | 52 万 App 收入、下载、增速、430+ 热门赛道、300+ 早鸟独苗、1,241 万评论、四平台买量素材 | 确定性扫描器（Python 标准库单文件），支持 iOS / Expo / RN / Flutter：26 条拒审规则，给出 `文件:行号`、对应审核条款和改法 |
| **免登录体验** | **完全免费、免登录** | **完全免费、免登录**（在线浏览、预览、复制源码） | **完全免费、免登录**（`index.tsv` + `cards/*.md` + 全量高清屏） | **完全免费、免登录**（`ads_814_index.json` + `plays/*.md` + `reports/*.md` + 原片 MP4） | **每 IP 每天 3 次真实库只读试查**（`POST /mcp/trial/call`） | **完全免费、免登录**（本地运行、只读、不联网） |
| **完整解锁** | `npx skills add` 装完即全量可用 | 网页直接用：逐个预览，再复制 SwiftUI 或 Expo 源码 | 装完即用 + `search_flows` / `get_flow` MCP | 装完即全量可用（814 篇逐帧报告 + 26 张打法卡） | 完整 **15 工具远程 MCP**（30 秒免费登录，免绑卡） | 扫描器 + PreToolUse 提交拦截钩子 + Review Notes / 申诉回复流程，全部自带 |
| **入口** | `npx skills add komako-workshop/stringers` | [浏览移动端动效](https://stringers.io/motion/) | [浏览引导与付费墙](https://stringers.io/flows/) | [浏览视频推广](https://stringers.io/ads/) | [领取专属 MCP 地址](https://stringers.io/start.html) | [了解过审预检](https://stringers.io/preflight/) · [`cli/stringer-preflight`](cli/stringer-preflight)（单文件） |

---

## 快速开始 1：移动端 UI 设计（免登录）

```bash
npx skills add komako-workshop/stringers
```

装好以后，在 Claude Code、Cursor、Codex 等支持 Skill 的 Agent 里：

1. **说一句**「用 stringers 帮我设计这个界面」。新做一个 App、把丑界面换皮、去 AI 味，都是这一句。
2. **挑风格**。AI 挑 3 套反差明显的风格（有浅有深，其中一套大胆的），给你一条 `?pick=` 链接，每套 4 张真实 iOS 截图并排看；都不对味，就去 [stringers.io/styles](https://stringers.io/styles/) 逛全库，把风格名发回对话。
3. **落代码**。AI 锁定这套风格的 `DESIGN.md`，看一眼 4 屏参考图，再写 SwiftUI / Expo / React Native 界面，原有功能一个不删。之后的日常小改沿用现有风格，不会再跳出来让你选。

`?pick=` 链接示例：<https://stringers.io/styles/?pick=oat-margin,amber-roundel,citron-kite>

> 已经装了 Claude Code 插件的不用另装：插件自带同一个 Skill。

---

## 快速开始 2：52 万 App 商业情报（免登录试查 + 30 秒完整 MCP）

[什么值得做](https://stringers.io) 是面向独立开发者和小团队的 **App 商业情报库**，帮你回答两个核心问题：**现在做什么方向有机会；跑出来的产品是怎么拿到用户和赚到钱的。**

五个互补的数据层：

- **热门赛道（`list_waves` / `get_wave`）**：430+ 条赛道，知道谁先做出量、谁第几个跟进、近 3 个月新进者里有多少家月入 ≥ $1K。
- **早鸟新苗子（`list_early_apps`）**：300+ 个近期上架已开始赚钱、全库还没见到同款的 0 跟进独苗。
- **52 万 App 全量库与单品调研（`search_apps` / `list_apps` / `get_app` / `get_reviews` / `research_app` / `compare_apps` / `query_sql`）**：月收入、下载、7 天增速、评分、语言与内购区间、同开发者矩阵、1,241 万条真实用户评论与 1–2 星差评痛点、多国榜单历史、更新日志、四平台（Meta / Google / TikTok / Apple）实时与历史买量素材。
- **市场动态（`feed`）**：每天数据突然异动的小产品及原因调查。
- **打法库（`plays`）**：从真实起量案例归纳出的增长、冷启动与变现招数，支持按获客做法直接搜实证案例。

### 免登录直接试查（每 IP 每天 3 次）

只要通过 `npx skills add komako-workshop/stringers` 装了 Skill，不用配 MCP 就能立刻通过 `POST https://stringers.io/mcp/trial/call` 实测 8 个只读发现工具（`list_waves`、`get_wave`、`list_early_apps`、`search_apps`、`list_apps`、`get_app`、`feed`、`plays`）。

### 30 秒接上完整 15 工具 MCP（测试期免费）

1. 打开 [stringers.io/start.html](https://stringers.io/start.html) 登录（手机号 + 验证码，或 Google 账号；免绑卡）。
2. 复制配置提示词发给你的 Agent，或按下方手动配置。

你的专属地址格式：

```text
https://stringers.io/mcp/wt_xxxxxxxxxxxxxxxxxxxxxxxx
```

这个地址就是你的 Token，别发到公开的地方；泄露了可在页面点「换一个新地址」，旧的立刻失效。

#### Claude Code 插件（Skill + MCP 一次装齐）

```bash
/plugin marketplace add komako-workshop/stringers
/plugin install stringer@stringers
```

#### 手动配置

**Claude Code**

```bash
claude mcp add --transport http --scope user stringer https://stringers.io/mcp/<token>
```

**Cursor**（`~/.cursor/mcp.json`）

```json
{ "mcpServers": { "stringer": { "url": "https://stringers.io/mcp/<token>" } } }
```

**Codex**（`~/.codex/config.toml`）

```toml
[mcp_servers.stringer]
url = "https://stringers.io/mcp/<token>"
```

**ChatGPT 深度研究 / 仅支持 `search` + `fetch` 的连接器**：使用 `https://stringers.io/mcp/oai/<token>`。

**仅支持本地 stdio 命令的客户端**：安装下方命令行，配置成运行 `stringer mcp`。

---

## 快速开始 3：App Store 过审预检（免登录，本地运行）

`stringer-preflight` 是一个零依赖的 Python 3 单文件。它只读你的工程，不改任何文件，也不联网。

```bash
# 方式 A：已经装了 Skill / 插件？扫描器已随 Skill 打包，无需下载：
#   python3 <skill-dir>/scripts/stringer-preflight .
# 方式 B：克隆仓库（先自行审阅，或检出某个 tag / 固定 commit），原地运行：
git clone https://github.com/komako-workshop/stringers && alias stringer-preflight="python3 $PWD/stringers/cli/stringer-preflight"

stringer-preflight .                                  # 扫描 iOS / Expo / React Native / Flutter 工程
stringer-preflight . --json                           # 输出 JSON 报告
stringer-preflight . --strict                         # HIGH 也按不通过处理（退出码 2）
stringer-preflight . --metadata fastlane/metadata     # 顺带检查名称 / 副标题 / 关键词 / 描述 / 链接
```

每条问题按 `CRITICAL` / `HIGH` / `WARN` 分级，带规则编号、对应的苹果审核条款、`文件:行号` 和改法，最后给出结论 `Verdict: BLOCKED | HIGH | WARN | CLEAR`（不通过时退出码为 `2`）。26 条规则覆盖：

- **隐私与权限**：用了 Required Reason API 却没有或没写全 `PrivacyInfo.xcprivacy`、接了追踪 SDK 却没做 ATT、用了相机 / 相册 / 定位 / 麦克风却没写用途说明、用途说明是占位符或太含糊。
- **账号、AI 与内购**：有第三方登录却没有 Sign in with Apple、能注册却不能在 App 内删除账号、调用外部 AI 服务却没有告知、有内购却没有「恢复购买」、付费墙没有使用条款和隐私政策链接。
- **构建卫生**：`localhost` / ngrok 地址、写死的线上密钥、`Lorem ipsum`、跳过登录或付费墙的开关、私有 API、明文 `http://` 链接、`UIWebView`、全局关闭 ATS。
- **商店元数据**：名称 / 副标题 / 关键词超长、提到其他平台、隐私政策和支持链接缺失或是占位符。

注释、`#if DEBUG`、`#Preview`、`__DEV__` / `kDebugMode` 分支、测试代码和第三方依赖都会被排除，报出来的就是会随包上线的内容。两千个文件的工程大约一秒扫完。确认是误报的，在那一行加 `// preflight-ignore: IOS-BUILD-005`，或在 `.stringers-preflight.json` 里按工程关闭。

装了 Skill 之后，直接对 Agent 说「帮我做一次提审检查」即可：它先跑扫描器，只按最小改动修你同意修的问题，再生成 `REVIEW_NOTES.md`；如果已经被拒审，则帮你起草一份客观平和的 Resolution Center 回复。

### 可选：还有 CRITICAL 问题时拦住 `eas submit` / `fastlane deliver`

钩子只在提交和归档命令上触发扫描（`eas submit`、`fastlane deliver` / `pilot` / `release`、`xcrun altool --upload-app`、`xcodebuild archive`、`flutter build ipa`），其他命令直接放行。

**Claude Code**（`.claude/settings.json`）

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash", "hooks": [{ "type": "command", "command": "stringer-preflight --hook" }] }
    ]
  }
}
```

**Cursor**（`.cursor/hooks.json`）

```json
{ "version": 1, "hooks": { "beforeShellExecution": [{ "command": "stringer-preflight --hook" }] } }
```

确认要照常提交时，单次放行：`STRINGER_PREFLIGHT_OK=1 eas submit ...`。

---

## 能问什么

- 用 stringers 帮我重做这个 SwiftUI 界面，去掉 AI 味。
- 最近有哪些 App 赛道新进去的人也能赚到钱？哪些早鸟新苗子刚起步还没人跟？
- 做「按预算排一周晚饭」的 App 有多少个？各自月入多少、第几个进场、谁在买量？
- 这个 App（贴商店链接）月入多少、1–2 星差评痛点是什么、在 Meta / Google / TikTok / Apple 投了什么广告？
- 我做了一个工具 App 没人知道，有哪些可照抄的起量打法和实证案例？
- 帮我给这个 Expo App 做一次提审检查：先跑扫描器，告诉我哪些地方会被拒，只修我同意修的。
- 被拒审了，理由是 5.1.1(v)，这是 Resolution Center 的原文，帮我找到原因并起草回复。

---

## 工具清单（15 个）

只读工具均已标注 `readOnlyHint: true`（Codex 等客户端无需每次弹窗确认）。

| 工具 | 免登录试查 | 做什么 |
|---|:---:|---|
| `search_flows` | 支持 | 检索真机实采的高收入 App 引导与付费墙库（按品类、关键词、月入、退出挽留、试用时间轴、提前好评筛选） |
| `get_flow` | 支持 | 取单款 App 完整纯客观 `FLOW.md` 索引（商业真值头 + 每屏 1 行原文 + 全部高清单屏 URL） |
| `list_waves` | 支持 | 热门赛道列表，按近 3 月新进赚钱家数排；支持 `q` 混合搜、`category`、`store`、`detail=true`、`offset` |
| `get_wave` | 支持 | 单条赛道完整档案：定位、分析、逐月进场节奏、赚钱成员；传任意 App 可反查赛道与进场顺位 |
| `list_early_apps` | 支持 | 早鸟新苗子列表：近期上架已赚钱、0 跟进的独苗 |
| `search_apps` | 支持 | 在约 52 万 App 中语义+关键词混合搜，支持收入、下载、增速、小团队、零投放等条件 |
| `list_apps` | 支持 | 按条件筛一批 App 并排序，开头给总数，支持全文正则与翻页 |
| `get_app` | 支持 | 单 App 全维档案；按需附加 `reviews` / `charts` / `release_notes` / `ads` / `research` / `all`；连 MCP 后支持 `check_ads=true` 实时查广告 |
| `feed` | 支持 | 市场动态：每日突然异动的小产品及原因调查 |
| `plays` | 支持 | 打法库：起量/冷启动/变现打法与实证案例检索（`case_q` / `case_key`） |
| `get_reviews` | 需连 MCP | 一次批量拉取 1–10 个 App 的星级分布和真实低分评论原文，快速归纳共同痛点 |
| `compare_apps` | 需连 MCP | 2–3 款竞品并排对比：收入、下载、主力市场、投放与真实 1–2 星差评 |
| `research_app` | 需连 MCP | 单个 App 全套调研真值材料 + 联网核查清单 |
| `query_sql` | 需连 MCP | 对 52 万 App 库跑只读 DuckDB SQL，算分布、分位数和跨品类统计 |
| `publish_board` | 需连 MCP | 把选出的赛道、早鸟和 App 打包成可交互网页清单（`https://stringers.io/appdb/#b/<id>`） |

---

## 商业情报命令行（可选，单文件零依赖）

```bash
curl -fsSL https://raw.githubusercontent.com/komako-workshop/stringers/main/cli/stringer -o ~/.local/bin/stringer && chmod +x ~/.local/bin/stringer
export STRINGER_KEY=wt_…
stringer waves
stringer waves --solo
stringer search "按超市价格排一周晚饭"
stringer apps --key https://apps.apple.com/us/app/…/id6759298323
stringer feed
stringer plays
```

---

## 仓库结构与许可

本仓库是公开接入层（说明、Claude Code 插件、Skill、命令行），采集与服务端不在这里。过审预检扫描器在 [`cli/stringer-preflight`](cli/stringer-preflight)，回归测试在 [`tests/test_preflight.py`](tests/test_preflight.py)（`python3 -m unittest discover -s tests -v`），Skill 的预检流程在 [`references/preflight.md`](skills/stringers/references/preflight.md)。代码 MIT 开源；网站文章、判断和数据版权归「什么值得做（Stringers）」所有，引用请注明出处并附链接。

---

## Star 趋势与支持

如果 Stringers 帮你省下了做设计的时间，或在提审前拦住了一次 App Store 拒审，欢迎给这个仓库点一颗 ★ Star，让更多独立移动开发者找到它。

<p align="center">
  <a href="https://star-history.com/#komako-workshop/stringers&Date">
    <img src="https://api.star-history.com/svg?repos=komako-workshop/stringers&type=Date" alt="komako-workshop/stringers 的 Star 趋势" width="640">
  </a>
</p>
