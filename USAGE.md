# love4vn 使用说明

本仓库存放 IPTV 播放列表与维护工具。所有列表已按频道 URL 去重、补齐 `#EXTM3U` 头并修正 `#EXTINF` 与 URL 的配对；整理前的原始快照保存在 `backup/pre-cleanup` 分支，可随时回滚。

## 1. 环境准备

```bash
python --version          # 建议 Python 3.10+
pip install -r requirements.txt
```

如需分辨率检测，还需安装 `ffmpeg`（包含 `ffprobe`）：

```bash
# Ubuntu / Debian
sudo apt-get install -y ffmpeg
# Windows: 从 https://ffmpeg.org/download.html 下载并把 bin 目录加入 PATH
```

依赖清单见 `requirements.txt`；标准库模块（如 `argparse`、`logging`、`concurrent.futures`）已从依赖中移除，避免 `pip install` 失败。

## 2. 播放列表文件说明

所有 `.m3u` / `.m3u8` 文件均可直接导入 VLC、PotPlayer、IPTV 播放器或作为 Xtream/M3U 源使用。重复频道只保留元数据最完整的一条。

| 文件 | 用途 / 来源 |
|---|---|
| `VTV.m3u` | VTV 系列频道；由原 `VTV` / `Grab_VTV` / `Time_VTV` / `VTV_sort` / `1dtVTV` 合并去重 |
| `CXT.m3u` | 综合体育主列表；由原 `CXT` / `IPTVSport` / `IPTV_CXT` / `hubsport` / `1IPTVICO` / `Out_Iptv_CXT` / `S_check` / `Live` 合并去重 |
| `Sports_Playlist.m3u` | Xtream 体育列表；由原 `Sports_Playlist` / `Sports_Playlist_Optimized` / `Xtreamplaylist_SPORTS` 合并去重 |
| `Mac_playlist_clean.m3u` | MAC 完整频道表；由原 `Mac_playlist_clean` / `Mac_playlist_selected` 合并去重 |
| `output.m3u` | output 主列表；由原 `output` / `output_clean` / `output_check` 合并去重，工作流检查结果也会写回此文件 |
| `Relax.m3u` | **整合新文件**：由原 `Relax1.m3u` + `Relax2.m3u` + `Relax3.m3u` 顺序合并去重（休闲/影视频道） |
| `Mac2M3uPlaylist.m3u` / `Mac2M3uPlaylist_SPORT.m3u` | `Mac2M3u.py` / `Xtream2M3u.py` 生成的 MAC 与体育频道表 |
| `main-selected.m3u` / `main_light-ott-selected.m3u` | 精选主列表与 Light-OTT 精选列表 |
| `Sport.m3u` | 中文体育频道（翻译工具的输入源） |
| `FSTV24.m3u8` | `fstv.py` 生成的 FSTV 频道列表 |
| `playlist.m3u8` | `Sport_Check.yml` 工作流下载待检列表的默认文件名 |

已删除：5 个空白/仅含 `#EXTM3U` 的占位文件（`000VTV.m3u`、`2dtVTV.m3u`、`VCTV.m3u`、`Sporten.m3u`、`Xtreamlist_Sports_All.m3u`）、12 MB 运行日志 `iptv_check.log`、`error_log.txt`，以及所有被合并或被新工具替代的旧文件。

## 3. 新工具：`playlist_check.py`（推荐）

统一的播放列表检查与去重工具，替代原来的 7 个高度重复的脚本（`IPTV_Playlist_Check.py`、`Live_check.py`、`Sport_check.py`、`Sport_check_fixed.py`、`Sport_check_v2.py`、`Time_sort.py`、`VTV_sort.py`）。

已修复的故障：原脚本中 `status_code >= 0` 恒为真导致失效频道被误判为可用、`Live2.m3u` 不存在导致崩溃、UTF-8 BOM 解析失败、ffprobe 输出解析异常，以及分辨率标签正则错误。

### 参数

| 参数 | 默认值 | 说明 |
|---|---|---|
| `-i`, `--input` | `CXT.m3u` | 输入 M3U 文件路径 |
| `-o`, `--output` | `checked.m3u` | 输出 M3U 文件路径 |
| `--skip-url-check` | 关 | 跳过联网检测，仅做去重与格式修复（最快） |
| `--skip-resolution-check` | 关 | 跳过 ffprobe 分辨率检测 |
| `--min-resolution` | 无 | 只保留指定及以上分辨率：`SD` / `HD` / `FHD` / `4K` |
| `--url-timeout` | `10.0` | 单个 URL 连通性超时（秒） |
| `--resolution-timeout` | `20.0` | 单个流分辨率检测超时（秒） |
| `--url-workers` | `40` | 并发 URL 检测线程数 |
| `--resolution-workers` | `8` | 并发分辨率检测线程数 |
| `--sort` | 关 | 按频道名排序输出 |

### 用法示例

```bash
# 1) 只整理去重、修复格式，不联网（几秒钟完成）
python playlist_check.py -i CXT.m3u -o checked.m3u --skip-url-check --skip-resolution-check

# 2) 检测频道是否在线，输出可用列表
python playlist_check.py -i CXT.m3u -o checked.m3u --skip-resolution-check

# 3) 检测并只保留 HD 及以上频道，按名称排序
python playlist_check.py -i CXT.m3u -o checked.m3u --min-resolution HD --sort

# 4) 提高并发、缩短超时，快速批量检测
python playlist_check.py -i Sports_Playlist.m3u -o checked.m3u --url-timeout 5 --url-workers 80 --skip-resolution-check
```

> `checked.m3u` 与 `S_check.m3u` 已加入 `.gitignore`，属于临时检查结果，不会再次作为重复文件入库。

## 4. 其他工具速查

| 工具 | 用途 | 基本用法 |
|---|---|---|
| `IPTV_checker.py` | 高级流检测（重试、地区限制、代理测速、截图、码率、分辨率筛选） | `python IPTV_checker.py output.m3u --filter-min-res 720p --output-playlist output.m3u`；`python IPTV_checker.py -h` 查看全部参数 |
| `Xtreamlist2M3u.py` | 读取 `Xtream_List.txt` 生成 `Xtreamlist_Sports_All.m3u`（已修复运行时自动 `pip install pytz` 的问题） | 编辑 `Xtream_List.txt` 后直接 `python Xtreamlist2M3u.py` |
| `Xtream2M3u.py` | 单个 Xtream `get.php` / `player_api.php` 链接转 M3U，输出 `Mac2M3uPlaylist.m3u` 与 `Mac2M3uPlaylist_SPORT.m3u` | 在脚本中修改 `url_input` 后运行 `python Xtream2M3u.py` |
| `Mac2M3u.py` | 读取 `Mac_List.txt` 将 MAG MAC 面板转换为 Xtream/M3U，运行时生成 `Mac2Xtream.txt`（已加入 `.gitignore`）与 `Mac2M3uPlaylist.m3u` | 维护 `Mac_List.txt` 后运行 `python Mac2M3u.py` |
| `maclist.py` | 通过 MAG 门户获取频道列表，输出 `Mac2M3uPlaylist.m3u` | 填写面板地址与 MAC 后运行 `python maclist.py` |
| `M3U_list.py` | 从多个 EPG / 公开源汇总生成 `output.m3u` | `python M3U_list.py` |
| `transcribe.py` | 将中文频道名逐行翻译为英文，输出 `translate_chinese.txt` / `translate_english.txt` | `python transcribe.py --src_ch Sport.m3u`（不再强制要求 `Sporten.m3u` 存在） |
| `fstv.py` | 抓取并生成 `FSTV24.m3u8`（需 `playwright`、`beautifulsoup4`） | `python fstv.py` |
| `Xtream.py` | 批量探测内置 Xtream 面板列表 | `python Xtream.py` |

`Xtream_List.txt`、`Mac_List.txt`、`proxy_list.txt` 为各工具的输入/配置文件，按需编辑其中的地址与凭据后再运行。运行 `Mac2M3u.py` 生成的 `Mac2Xtream.txt` 属于临时报告，已加入 `.gitignore`。

### Xtream / Stalker 凭据有效性校验（2026-12-30）

通过 Xtream `player_api.php`（检查 `user_info.auth`）与 Stalker `portal.php` 握手/资料接口逐条检测：

- **已删除 3 条明确过期条目**：
  - `Xtream_List.txt`：`zaintv.xyz`（`auth=0`）、`cistakosuza.petica.info`（HTTP 401）
  - `Mac_List.txt`：`ip.king-cobra.eu`（HTTP 404）
- **保留但当前网络无法验证的 3 条**：`line.4k-soy.cc`、`egaletv.cc`、`4kplay.nl`（代理拒绝或连接被远端关闭，未获得明确鉴权失败证据，故保守保留，已在文件注释中标注）
- 删除了过期的转换失败日志 `Mac2Xtream.txt`

后续可重新执行校验，若新网络环境下这些条目也返回 401 / `auth=0` / 404，再将其移除。

## 5. GitHub Actions 工作流

| 工作流 | 触发方式 | 行为 |
|---|---|---|
| `.github/workflows/IPTV_checker.yml` | 每 6 小时、推送 `output.m3u` 或手动触发 | 用 `IPTV_checker.py` 过滤低于 720p 的频道，并把结果写回 `output.m3u`（已修复原 `.ym` 错误扩展名、依赖与强制推送） |
| `.github/workflows/Sport_Check.yml` | 手动触发，可指定播放列表 URL、线程数与超时 | 下载列表到 `playlist.m3u8`，用 `playlist_check.py` 检测并上传 `playlistchecked.m3u8` 为 artifact |
| `.github/workflows/Sporten.yml` | 手动触发或推送 `Sport.m3u` | 运行 `transcribe.py` 翻译并提交 `translate_*.txt` |

> 说明：工作流会访问外部流媒体地址，建议在 fork 后按需修改 cron 与参数再启用。

## 6. 回滚

如需恢复整理前的任意文件：

```bash
git checkout backup/pre-cleanup -- <文件路径>   # 恢复单个文件
git checkout backup/pre-cleanup                 # 切换到整理前快照
```
