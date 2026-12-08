# 抖音开放 CLI 安装指南（摘自官方）

官方原文：`https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md`

支持 macOS、Linux、Windows 的 Intel/AMD 及 ARM64 平台。安装脚本自动选择版本并安装配套 Skill。

## 本环境：Windows 安装（PowerShell 5.1 或 7）

下载安装脚本；查看并确认来源可信后执行。无需管理员权限或 Node.js：

```powershell
$installer = Join-Path $env:TEMP "douyin-open-cli-install.ps1"
Invoke-WebRequest -UseBasicParsing `
  "https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.ps1" `
  -OutFile $installer
# 确认脚本内容和来源后执行；Bypass 只作用于这个进程，不修改系统执行策略。
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer -AddToPath
```

- 默认 CLI 位置：`%LOCALAPPDATA%\douyin-open-cli\bin\douyin-open-cli.exe`
- 默认 Skill 位置：`%USERPROFILE%\.agents\skills\douyin-open-cli\`
- `-AddToPath` 仅追加用户级 PATH；重新打开终端及 Agent 后可用 `douyin-open-cli`。不传该选项则可直接用完整路径执行。
- 自定义 Skill 目录：`-SkillsDir "$HOME\.codex\skills"`；自定义二进制目录 `-BinDir`；指定发行目录 `-ArchiveDir`；指定渠道 `-Channel`；指定绝对配置目录 `-ConfigDir` 或环境变量 `DOUYIN_OPEN_CLI_CONFIG_DIR`。
- `-Force` 更新已有安装器管理文件，不覆盖未管理的 Skill 或手动安装的可执行文件。
- 遵守组织脚本执行策略；被策略阻止时用下方手动安装，不修改组织策略。

### Windows ZIP 手动安装（安装脚本不可用时）

```powershell
$base = "https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli"
$versionResponse = Invoke-WebRequest -UseBasicParsing `
  "https://open.douyin.com/api/douyin/v1/cli/version/"
$version = ($versionResponse.Content | ConvertFrom-Json).data.latest_version.Trim()
if ($version -notmatch '^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?$') { throw "Invalid version" }
$arch = switch ([System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()) {
  "Arm64" { "arm64" }
  "X64" { "amd64" }
  default { throw "Unsupported CPU architecture" }
}
$name = "douyin-open-cli-$version-windows-$arch.zip"
Invoke-WebRequest -UseBasicParsing "$base/$name" -OutFile $name
$manifest = (Invoke-WebRequest -UseBasicParsing "$base/SHA256SUMS-$version").Content
$entry = $manifest -split "`n" | Where-Object { $_.Trim().EndsWith("  $name") }
if (@($entry).Count -ne 1) { throw "Missing or ambiguous checksum" }
$expected = ($entry.Trim() -split '\s+')[0]
if ((Get-FileHash -Algorithm SHA256 $name).Hash -ne $expected) { throw "Checksum mismatch" }
Expand-Archive -LiteralPath $name -DestinationPath ".\douyin-open-cli-$version"
& ".\douyin-open-cli-$version\douyin-open-cli.exe" --version
```

手动安装时，把解压出的 `skills/douyin-open-cli/` 放入所用 Agent 的 Skill 目录；不要覆盖自己维护的同名 Skill。

## macOS / Linux 安装

```sh
tmp_dir="$(mktemp -d)"
curl --fail --location --proto '=https' --proto-redir '=https' \
  'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' \
  --output "$tmp_dir/install.sh" &&
sh "$tmp_dir/install.sh"
```

默认 CLI `~/.local/bin/douyin-open-cli`，Skill `~/.agents/skills/douyin-open-cli/`。找不到命令时 `export PATH="$HOME/.local/bin:$PATH"`。自定义目录传 `--bin-dir` 和 `--skills-dir`。

## 扫码登录

```sh
douyin-open-cli auth login
```

抖音扫描二维码并确认授权。已有有效且满足当前权限要求的登录状态时直接复用。

Windows 加入 PATH 后用 `douyin-open-cli auth login`；当前目录运行时用 `& .\douyin-open-cli.exe auth login`。根据返回的 `qr_image_path` 打开二维码；**Agent 应直接展示该 PNG**。登录申请本版本全部默认权限。

Agent 可用非阻塞流程：

```sh
douyin-open-cli auth login --begin
# 展示返回的 qr_image_path，用户确认后执行：
douyin-open-cli auth login --complete
```

若仍返回 `pending`，按 `retry_after_seconds` 等待后再次检查。

## 查看命令

```sh
douyin-open-cli -h
douyin-open-cli video -h
douyin-open-cli video list -h
douyin-open-cli video list --count 10
```

按需读取 Skill 中的子命令参考。写入操作需要用户确认并传 `--yes`；可先用 `--dry-run` 预览。

## 更新

普通命令每 24 小时检测最新版（macOS/Linux 自动升级二进制与 Skill；**Windows 暂不支持自升级**，用下方 PowerShell 方式更新）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $installer -Force -AddToPath
```

首次使用自定义目录时，更新也传入相同的 `-BinDir`、`-SkillsDir`。PowerShell 复杂 JSON 优先放在无 BOM 的 UTF-8 文件中，用 `--data '@C:\path\request.json'` 传入；不要照搬 Bash 的 `\` 换行语法。

## 渠道安装（可选）

安装器把渠道写入用户配置目录的 `douyin-open-cli/channel`，普通升级保留该值。支持值：`aihsx`（小红书创作者）、`kaka`（兴趣卡官号）、`zhendi`（兴趣卡小程序）、`kpznx`（开放平台站内信）、`syhcb`（商业化传播）。缺失或非法时按 `cli` 处理。安装后不要随意改 `DOUYIN_OPEN_CLI_CONFIG_DIR`，否则 CLI 读不到之前的渠道标记。
