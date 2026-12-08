# 抖音开放 CLI 常用命令速查

> 完整权威命令以安装后 `douyin-open-cli -h` 及 `%USERPROFILE%\.agents\skills\douyin-open-cli\` 下的子命令参考为准。本文件只列本专家常用流程。

## 认证 / 登录

```sh
# 非阻塞登录（推荐给 Agent）
douyin-open-cli auth login --begin      # 返回 qr_image_path → 展示 PNG 给用户扫码
douyin-open-cli auth login --complete   # 用户手机确认后调用；pending 则按 retry_after_seconds 等待再查

# 阻塞式登录（交互式）
douyin-open-cli auth login
```

Windows 当前目录运行用 `& .\douyin-open-cli.exe auth login`。

## 作品采集（核心）

```sh
douyin-open-cli -h                       # 总帮助
douyin-open-cli video -h                 # video 子命令帮助
douyin-open-cli video list -h            # list 参数帮助
douyin-open-cli video list --count 10    # 拉取最近 10 条作品
```

采集字段映射（每条作品）：

| 报告字段 | 说明 | 取不到时 |
|---------|------|---------|
| 发布时间 | 作品发布日期 | `null` + 标不可得 |
| 播放 | 公开播放量 | `null` |
| 完播率 | 完播指标 | `null` |
| 点赞 | 公开点赞数 | `null` |
| 收藏 | 公开收藏数 | `null` |
| 转发 | 公开转发数 | `null` |
| 评论数 | 公开评论总数 | `null` |
| 来源 | 作品ID / 账号 / 采集时点 | 三要素必留 |

> 🔴 读数只认 CLI 真实返回，**禁估算、禁编造**。派生指标（比率/趋势）用明确公式算，不手填。若 CLI 不直接返回「完播率」，按实际可得字段如实标注，不得推算成既成事实。

## 评论采集

评论区用 CLI 提供的评论相关子命令（以 `douyin-open-cli -h` 实际列出的为准，可能为 `comment` 等子命令）。纪律：

- 只读公开可见部分，不做越界爬取。
- TOP 高赞只作排序权重，不作事实依据。
- 先脱敏（去姓名/手机号/账号 ID）再入分析。
- 同型 ≥3 条才算高频痛点，不足标【低频·待验证】。

## 写入操作（投稿链路，默认不用）

```sh
douyin-open-cli <写命令> --dry-run      # 先预览
douyin-open-cli <写命令> --yes          # 用户确认后才执行
```

> 🔴 本专家默认**不执行任何写入/投稿命令**。仅在「合规质检专家校验通过 + 团长明确授权 + 用户确认 `--yes`」三齐时，才允许进入投稿链路。

## 更新 / 版本

```sh
douyin-open-cli --version
douyin-open-cli self update --check     # macOS/Linux；Windows 不支持 self update
douyin-open-cli self update             # macOS/Linux
```

Windows 更新：重新下载 `install.ps1` 执行 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer -Force -AddToPath`。

## PowerShell 复杂 JSON 传参

复杂 JSON 放在无 BOM 的 UTF-8 文件中，用：

```powershell
douyin-open-cli <命令> --data '@C:\path\request.json'
```

不要照搬 Bash 的 `\` 换行语法。
