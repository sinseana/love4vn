📜 Notice:

💡 The scripts and links provided on this GitHub page are for informational and educational purposes only. No files are hosted here; all links and information are publicly available on the web. We do not claim responsibility for any issues, damages, or losses that may arise from the use of these scripts or links. Users are advised to use them at their own risk and discretion.

🎯 The scripts and information are provided 'as is,' without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose, and non-infringement. We make no guarantee that the scripts will be error-free or suitable for any specific purpose.

⚡ This repository contains links to third-party websites or content. We do not control, endorse, or assume responsibility for the content, privacy policies, or practices of any third-party websites or services.

🧨 Always review and test any code or links before implementing them in your projects. You assume all risks associated with the implementation of this information.

---

## 整理说明（2026-12-30）

本仓库已合并重复内容并修复故障；整理前的完整快照保存在 `backup/pre-cleanup` 分支。

### 播放列表（已按频道 URL 去重并修复 #EXTM3U / #EXTINF 配对）
- `VTV.m3u` — VTV 系列频道（合并原 VTV / Grab_VTV / Time_VTV / VTV_sort / 1dtVTV）
- `CXT.m3u` — 综合体育频道（合并原 CXT / IPTVSport / IPTV_CXT / hubsport / 1IPTVICO / S_check 等）
- `Sports_Playlist.m3u` — Xtream 体育频道（合并原 Sports_Playlist / Optimized / Xtreamplaylist_SPORTS）
- `Mac_playlist_clean.m3u` — MAC 完整频道表（合并原 clean / selected）
- `output.m3u` — output 系列（合并原 output / output_clean）
- `Relax.m3u`, `Sport.m3u`, `Mac2M3uPlaylist.m3u`, `Mac2M3uPlaylist_SPORT.m3u`,
  `main-selected.m3u`, `main_light-ott-selected.m3u`, `FSTV24.m3u8`, `playlist.m3u8`
- `playlist_check.py` 的检查结果默认输出为 `checked.m3u`，已加入 `.gitignore`，避免重复文件再次入库

### 图形界面（GUI，推荐不想用命令行时使用）
- **双击 `start_gui.bat`**，或运行 `python love4vn_gui.py`（无控制台窗口可用 `pythonw love4vn_gui.py`）
- 仅依赖 Python 标准库 `tkinter`，界面可配置全部 10 个工具的参数、实时查看日志、随时停止，并内置「检查依赖」按钮
- 每个工具另有独立启动器 `*_gui.py`，例如 `python playlist_check_gui.py` 直达对应工具
- 详细说明见 [USAGE.md](USAGE.md) 的「图形界面」章节

### 工具脚本
- `playlist_check.py` — 统一的播放列表检查/去重工具（替代 7 个重复的 `*_check*.py`）
  - 仅整理去重：`python playlist_check.py -i CXT.m3u -o checked.m3u --skip-url-check --skip-resolution-check`
  - 联网检测：`python playlist_check.py -i CXT.m3u -o checked.m3u --skip-resolution-check`
- `IPTV_checker.py` — 高级流检测工具（分辨率、地区限制、代理等）
- `Xtreamlist2M3u.py` — Xtream 列表转 M3U（替代原 `.py0` / `_00` / `_Backup` / `_backup2` 备份）
- `Xtream2M3u.py`, `Xtream.py`, `Mac2M3u.py`, `maclist.py`, `M3U_list.py`, `fstv.py`, `transcribe.py` — 其余专用工具

### 详细使用说明
完整参数、示例与工作流说明见 [USAGE.md](USAGE.md)。

### 依赖
`pip install -r requirements.txt`
