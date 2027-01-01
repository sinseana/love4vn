#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""love4vn IPTV 工具图形界面（Python 标准库 tkinter，无需额外依赖）。

用法：
    python love4vn_gui.py                 # 打开工具箱，默认选中第一个工具
    python love4vn_gui.py playlist_check  # 直接打开指定工具的标签
    pythonw love4vn_gui.py                # 双击启动且不显示控制台窗口

每个工具也有独立的 *_gui.py 启动器，例如 python playlist_check_gui.py。
"""

import argparse
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)")


def f(name, label, default="", help_text=""):
    return {"type": "file_open", "name": name, "label": label, "default": default, "help": help_text}


def s(name, label, default="", help_text=""):
    return {"type": "file_save", "name": name, "label": label, "default": default, "help": help_text}


def t(name, label, default="", help_text=""):
    return {"type": "text", "name": name, "label": label, "default": default, "help": help_text}


def n(name, label, default="", kind="float", help_text=""):
    return {"type": kind, "name": name, "label": label, "default": default, "help": help_text}


def c(name, label, default=False, help_text=""):
    return {"type": "check", "name": name, "label": label, "default": default, "help": help_text}


def o(name, label, options, default="", help_text=""):
    return {"type": "combo", "name": name, "label": label, "options": options,
            "default": default, "help": help_text}


def info(label, files, help_text=""):
    return {"type": "info", "label": label, "files": files, "help": help_text}


TOOLS = [
    {
        "key": "playlist_check",
        "script": "playlist_check.py",
        "title": "播放列表检查与去重",
        "desc": "统一检查器：去重、修正 M3U 格式、可选在线与分辨率检测（推荐日常使用）",
        "fields": [
            f("input", "输入列表 (-i)", "CXT.m3u", "待处理的 .m3u / .m3u8 文件"),
            s("output", "输出列表 (-o)", "checked.m3u", "结果保存路径"),
            o("min-resolution", "最低分辨率", ["", "SD", "HD", "720p", "1080p", "4K"], "", "留空表示不过滤"),
            c("skip-url-check", "跳过链接可用性检测", True, "勾选后仅做去重与格式修复，不联网"),
            c("skip-resolution-check", "跳过分辨率检测", True, "勾选后不调用 ffprobe"),
            c("sort", "按频道名称排序", False, ""),
            n("url-timeout", "链接超时秒数", "10.0", "float"),
            n("resolution-timeout", "分辨率检测超时秒数", "20.0", "float"),
            n("url-workers", "链接检测并发数", "40", "int"),
            n("resolution-workers", "分辨率检测并发数", "8", "int"),
        ],
    },
    {
        "key": "IPTV_checker",
        "script": "IPTV_checker.py",
        "title": "深度频道体检",
        "desc": "高级检测：分组、正则筛选、地域封锁探测、截图、码率分析与按分辨率过滤",
        "fields": [
            {**f("playlist", "输入列表（位置参数）", "output.m3u", "待检测的 M3U8 列表"), "flag": ""},
            o("filter-min-res", "最低分辨率", ["", "720p", "1080p", "4K"], "", "留空表示不过滤"),
            s("output-playlist", "过滤后输出列表", "", "留空则不写过滤后的列表"),
            t("group", "仅检测分组 (-g)", "", "例如 VTV"),
            t("channel_search", "频道名正则 (-c)", "", "例如 ^VTV"),
            t("output", "频道明细 CSV (-o)", "", "导出检测结果"),
            f("proxy-list", "代理列表 (-p)", "", "用于地域封锁测试"),
            n("timeout", "单频道超时 (-t)", "10.0", "float"),
            n("extended", "失效频道复测秒数 (-e)", "", "int", "留空不启用复测"),
            n("retries", "重试次数", "6", "int", "0-10"),
            n("workers", "并发线程 (-w)", "4", "int", "1-20"),
            o("backoff", "重试退避策略 (-B)", ["", "none", "linear", "exponential"], "linear", ""),
            o("verbosity", "日志详细度 (-v)", ["", "0", "1 (-v)", "2 (-vv)"], "", ""),
            c("split", "拆分可用/失效/封锁列表 (-s)", False, ""),
            c("rename", "重命名频道附加清晰度信息 (-r)", False, ""),
            c("test-geoblock", "使用代理验证地域封锁 (-tg)", False, ""),
            c("skip_screenshots", "跳过截图", False, ""),
            c("profile-bitrate", "统计平均码率 (-b)", False, "需 ffmpeg，较慢"),
            c("insecure", "忽略 SSL 证书 (-k)", False, ""),
        ],
    },
    {
        "key": "Xtreamlist2M3u",
        "script": "Xtreamlist2M3u.py",
        "title": "Xtream 账号批量转 M3U",
        "desc": "读取 Xtream_List.txt 中的面板账号，批量拉取并生成 Xtreamlist_Sports_All.m3u",
        "fields": [
            info("固定输入 / 输出文件", ["Xtream_List.txt", "Xtreamlist_Sports_All.m3u"],
                 "编辑 Xtream_List.txt 后点击运行；生成结果见 Xtreamlist_Sports_All.m3u"),
        ],
    },
    {
        "key": "Xtream2M3u",
        "script": "Xtream2M3u.py",
        "title": "单个 Xtream 链接转 M3U",
        "desc": "根据单个 get.php / player_api.php 链接拉取频道，输出 M3U 与体育频道列表",
        "fields": [
            t("url", "Xtream 链接 (--url)", "", "格式：http://域名:端口/get.php?username=...&password=...；留空使用脚本内置链接"),
        ],
    },
    {
        "key": "Mac2M3u",
        "script": "Mac2M3u.py",
        "title": "Stalker/MAG 面板批量转换",
        "desc": "读取 Mac_List.txt，将 MAG MAC 面板转换为 Xtream 凭据并生成 Mac2M3uPlaylist.m3u",
        "fields": [
            info("固定输入 / 输出文件", ["Mac_List.txt", "Mac2Xtream.txt", "Mac2M3uPlaylist.m3u"],
                 "编辑 Mac_List.txt 后点击运行；转换报告 Mac2Xtream.txt 不会提交到 Git"),
        ],
    },
    {
        "key": "maclist",
        "script": "maclist.py",
        "title": "单个 MAG/MAC 频道抓取",
        "desc": "通过 Stalker portal 握手与订阅校验，按单个面板地址与 MAC 抓取频道列表",
        "fields": [
            t("url", "门户地址 (--url)", "", "例如 http://example.com/c/；留空使用脚本内置地址"),
            t("mac", "MAC 地址 (--mac)", "", "例如 00:1A:79:04:0F:AD；留空使用脚本内置 MAC"),
        ],
    },
    {
        "key": "M3U_list",
        "script": "M3U_list.py",
        "title": "多源 EPG / M3U 汇总",
        "desc": "抓取内置 EPG 与公开列表源，去重整理后生成 output.m3u",
        "fields": [
            info("固定输出文件", ["output.m3u"], "数据源写在脚本中；运行后生成 output.m3u"),
        ],
    },
    {
        "key": "fstv",
        "script": "fstv.py",
        "title": "FSTV24 网页频道抓取",
        "desc": "使用 Playwright 无头浏览器抓取 FSTV24 页面并生成 FSTV24.m3u8（需安装 playwright 与浏览器）",
        "fields": [
            info("固定输出文件", ["FSTV24.m3u8"], "首次使用需执行 playwright install chromium"),
        ],
    },
    {
        "key": "Xtream",
        "script": "Xtream.py",
        "title": "M3U 链接侧边面板探测",
        "desc": "输入一条 M3U 链接，解析凭据并探测同域名的侧边面板（结果写入 HITS 目录）",
        "fields": [
            t("url", "M3U 链接 (--url)", "", "留空则按原脚本方式在控制台提示输入；在 GUI 中请填写以便直接运行"),
        ],
    },
    {
        "key": "transcribe",
        "script": "transcribe.py",
        "title": "中英文字幕翻译",
        "desc": "对中英文本做对照翻译，输出 translate_chinese.txt 与 translate_english.txt",
        "fields": [
            f("src_ch", "中文输入文件 (--src_ch)", "", "例如 translate_chinese.txt"),
            f("src_en", "英文输入文件 (--src_en)", "", "例如 translate_english.txt"),
        ],
    },
]


class ToolGUI:
    def __init__(self, root, selected_key=None):
        self.root = root
        self.root.title("love4vn IPTV 工具箱 (GUI)")
        self.root.geometry("1060x740")
        self.root.minsize(880, 600)

        self.vars = {}
        self.widgets = {}
        self.proc = None
        self.log_queue = queue.Queue()
        self.current_tool = None
        self.running = False

        self.workdir_var = tk.StringVar(value=HERE)
        self.python_var = tk.StringVar(value=sys.executable)
        self.status_var = tk.StringVar(value="就绪")

        self._build_ui()
        keys = [tool["key"] for tool in TOOLS]
        start = keys.index(selected_key) if selected_key in keys else 0
        self.select_tool(keys[start])
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(100, self._poll_log)

    def _build_ui(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("vista" if sys.platform == "win32" else "clam")
        except tk.TclError:
            pass
        default_font = ("Microsoft YaHei UI", 9) if sys.platform == "win32" else ("TkDefaultFont", 9)
        self.root.option_add("*Font", default_font)

        top = ttk.Frame(self.root, padding=(10, 8, 10, 6))
        top.pack(fill="x")
        ttk.Label(top, text="love4vn IPTV 工具箱", font=("Microsoft YaHei UI", 14, "bold")).grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))

        ttk.Label(top, text="工作目录：").grid(row=1, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.workdir_var, width=62).grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="浏览...", command=self._pick_workdir, width=8).grid(row=1, column=2, padx=2)
        ttk.Label(top, text="Python：").grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(top, textvariable=self.python_var, width=62).grid(row=2, column=1, sticky="ew", padx=4, pady=(4, 0))
        ttk.Button(top, text="浏览...", command=self._pick_python, width=8).grid(row=2, column=2, padx=2, pady=(4, 0))
        top.columnconfigure(1, weight=1)

        body = ttk.PanedWindow(self.root, orient="horizontal")
        body.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        left = ttk.Frame(body, width=230)
        body.add(left, weight=0)
        ttk.Label(left, text="工具列表", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(0, 6))
        self.listbox = tk.Listbox(left, activestyle="dotbox", exportselection=False)
        self.listbox.pack(fill="both", expand=True)
        for tool in TOOLS:
            self.listbox.insert("end", f"  {tool['title']}")
        self.listbox.bind("<<ListboxSelect>>", self._on_list_select)

        right = ttk.Frame(body)
        body.add(right, weight=1)

        header = ttk.Frame(right)
        header.pack(fill="x", pady=(0, 6))
        self.title_var = tk.StringVar()
        self.desc_var = tk.StringVar()
        ttk.Label(header, textvariable=self.title_var, font=("Microsoft YaHei UI", 12, "bold")).pack(anchor="w")
        ttk.Label(header, textvariable=self.desc_var, foreground="#555555", wraplength=680,
                  justify="left").pack(anchor="w", pady=(2, 0))

        form_container = ttk.Frame(right)
        form_container.pack(fill="both", expand=True)
        self.form_canvas = tk.Canvas(form_container, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(form_container, orient="vertical", command=self.form_canvas.yview)
        self.form_frame = ttk.Frame(self.form_canvas)
        self.form_frame.bind("<Configure>", lambda e: self.form_canvas.configure(scrollregion=self.form_canvas.bbox("all")))
        self.form_canvas.create_window((0, 0), window=self.form_frame, anchor="nw")
        self.form_canvas.configure(yscrollcommand=scrollbar.set)
        self.form_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.form_canvas.bind_all("<MouseWheel>", self._on_form_wheel)

        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=8)
        self.run_btn = ttk.Button(actions, text="▶ 运行工具", command=self.run_tool)
        self.run_btn.pack(side="left")
        self.stop_btn = ttk.Button(actions, text="■ 停止", command=self.stop_tool, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        ttk.Button(actions, text="打开工作目录", command=self._open_workdir).pack(side="left", padx=6)
        ttk.Button(actions, text="检查依赖", command=self.check_deps).pack(side="left", padx=6)
        ttk.Button(actions, text="安装依赖", command=self.install_deps).pack(side="left", padx=6)
        ttk.Button(actions, text="清空日志", command=self._clear_log).pack(side="left", padx=6)
        ttk.Label(actions, textvariable=self.status_var, foreground="#006400").pack(side="right")

        log_frame = ttk.LabelFrame(self.root, text="运行日志", padding=(6, 4))
        log_frame.pack(fill="both", expand=False, padx=10, pady=(0, 8))
        self.log_text = tk.Text(log_frame, height=13, wrap="word", state="disabled",
                                bg="#161616", fg="#e8e8e8", insertbackground="#ffffff",
                                font=("Consolas", 9))
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")
        self.log_text.tag_configure("err", foreground="#ff7b72")
        self.log_text.tag_configure("info", foreground="#7ee787")

    def _on_form_wheel(self, event):
        c = self.form_canvas
        x1, y1 = c.winfo_rootx(), c.winfo_rooty()
        if x1 <= event.x_root <= x1 + c.winfo_width() and y1 <= event.y_root <= y1 + c.winfo_height():
            c.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _pick_workdir(self):
        path = filedialog.askdirectory(initialdir=self.workdir_var.get() or HERE)
        if path:
            self.workdir_var.set(os.path.abspath(path))

    def _pick_python(self):
        path = filedialog.askopenfilename(initialdir=os.path.dirname(self.python_var.get()) or HERE,
                                          filetypes=[("Python 解释器", "python*.exe python*"), ("所有文件", "*")])
        if path:
            self.python_var.set(path)

    def _open_workdir(self):
        path = os.path.abspath(self.workdir_var.get() or HERE)
        if os.path.isdir(path):
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        else:
            messagebox.showwarning("目录不存在", path)

    def _on_list_select(self, _event):
        sel = self.listbox.curselection()
        if sel:
            self.select_tool(TOOLS[sel[0]]["key"])

    def select_tool(self, key):
        if self.running:
            messagebox.showinfo("正在运行", "请先停止当前任务再切换工具")
            return
        tool = next((x for x in TOOLS if x["key"] == key), None)
        if not tool:
            return
        self.current_tool = tool
        self.title_var.set(f"{tool['title']}  —  {tool['script']}")
        self.desc_var.set(tool["desc"])
        idx = [x["key"] for x in TOOLS].index(key)
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(idx)
        self.listbox.see(idx)

        for child in self.form_frame.winfo_children():
            child.destroy()
        self.vars.clear()
        self.widgets.clear()

        row = 0
        for spec in tool["fields"]:
            kind = spec["type"]
            if kind == "info":
                box = ttk.LabelFrame(self.form_frame, text=spec["label"], padding=8)
                box.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=5)
                for fn in spec["files"]:
                    line = ttk.Frame(box)
                    line.pack(fill="x", pady=1)
                    ttk.Label(line, text=fn, width=36).pack(side="left")
                    ttk.Button(line, text="打开/编辑", width=10,
                               command=lambda p=fn: self._open_file(p)).pack(side="left")
                if spec.get("help"):
                    ttk.Label(box, text=spec["help"], foreground="#555555").pack(anchor="w", pady=(4, 0))
                row += 1
                continue

            ttk.Label(self.form_frame, text=spec["label"]).grid(row=row, column=0, sticky="w", padx=4, pady=4)
            default = str(spec.get("default", ""))
            if kind == "check":
                var = tk.BooleanVar(value=bool(spec.get("default", False)))
                ttk.Checkbutton(self.form_frame, variable=var, text="启用").grid(
                    row=row, column=1, sticky="w", padx=4, pady=4)
            elif kind == "combo":
                var = tk.StringVar(value=default)
                cb = ttk.Combobox(self.form_frame, textvariable=var, values=list(spec["options"]),
                                  state="readonly", width=48)
                cb.grid(row=row, column=1, sticky="w", padx=4, pady=4)
            else:
                var = tk.StringVar(value=default)
                ent = ttk.Entry(self.form_frame, textvariable=var, width=52)
                ent.grid(row=row, column=1, sticky="w", padx=4, pady=4)
                if kind in ("file_open", "file_save"):
                    btn_text = "选择..." if kind == "file_open" else "保存为..."
                    ttk.Button(self.form_frame, text=btn_text, width=9,
                               command=lambda v=var, k=kind: self._pick_file(v, k)).grid(
                                   row=row, column=2, sticky="w", padx=2, pady=4)
            self.vars[spec["name"]] = (kind, var)
            if spec.get("help"):
                ttk.Label(self.form_frame, text=spec["help"], foreground="#666666").grid(
                    row=row + 1, column=1, columnspan=2, sticky="w", padx=4)
                row += 1
            row += 1
        self.form_frame.update_idletasks()
        self.form_canvas.configure(scrollregion=self.form_canvas.bbox("all"))

    def _pick_file(self, var, kind):
        workdir = os.path.abspath(self.workdir_var.get() or HERE)
        if kind == "file_save":
            path = filedialog.asksaveasfilename(initialdir=workdir, initialfile=var.get())
        else:
            path = filedialog.askopenfilename(initialdir=workdir)
        if path:
            var.set(os.path.relpath(path, workdir) if os.path.dirname(os.path.abspath(path)) == workdir else path)

    def _open_file(self, name):
        workdir = os.path.abspath(self.workdir_var.get() or HERE)
        path = os.path.join(workdir, name)
        if not os.path.exists(path):
            messagebox.showinfo("文件不存在", f"尚未生成：{path}")
            return
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])

    def _build_command(self):
        tool = self.current_tool
        workdir = os.path.abspath(self.workdir_var.get() or HERE)
        script = os.path.join(workdir, tool["script"])
        if not os.path.isfile(script):
            raise FileNotFoundError(f"找不到脚本：{script}\n请确认「工作目录」指向 love4vn 仓库根目录")
        cmd = [self.python_var.get().strip() or sys.executable, "-u", script]

        for spec in tool["fields"]:
            if spec["type"] == "info":
                continue
            name = spec["name"]
            kind, var = self.vars[name]
            value = var.get()
            if kind == "check":
                if value:
                    cmd.append(self._flag_for(spec))
                continue
            if kind == "combo" and value == "":
                continue
            if isinstance(value, str):
                value = value.strip()
            if value == "" or value is None:
                continue
            if kind == "int":
                value = str(int(float(value)))
            elif kind == "float":
                value = str(float(value))
            elif kind == "combo" and name == "verbosity":
                cmd.append("-v" if value.startswith("1") else "-vv" if value.startswith("2") else "")
                continue
            cmd.append(self._flag_for(spec))
            cmd.append(str(value))
        return [x for x in cmd if x], workdir

    @staticmethod
    def _flag_for(spec):
        if "flag" in spec:
            return spec["flag"]
        label = spec["label"]
        m = re.search(r"\((-[^)]+)\)", label)
        if m:
            return m.group(1).split()[0]
        return "--" + spec["name"]

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _log(self, text, tag=None):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text, tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    @staticmethod
    def _child_env():
        """强制子进程以 UTF-8 输出，避免 Windows 下中文日志乱码。"""
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        return env

    def run_tool(self):
        if self.running:
            return
        try:
            cmd, workdir = self._build_command()
        except Exception as e:
            messagebox.showerror("无法启动", str(e))
            return
        self._log(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} | {self.current_tool['script']} =====\n", "info")
        self._log("命令：" + " ".join(cmd) + "\n\n")
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        try:
            self.proc = subprocess.Popen(
                cmd, cwd=workdir, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env=self._child_env(),
                creationflags=creationflags,
            )
        except Exception as e:
            self._log(f"启动失败：{e}\n", "err")
            return

        self.running = True
        self.run_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_var.set("运行中...")
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def _reader(self, proc):
        try:
            for line in proc.stdout:
                clean = ANSI_RE.sub("", line)
                self.log_queue.put(("line", clean))
        except Exception as e:
            self.log_queue.put(("line", f"[读取输出失败] {e}\n"))
        code = proc.wait()
        self.log_queue.put(("done", code))

    def _poll_log(self):
        try:
            while True:
                kind, payload = self.log_queue.get_nowait()
                if kind == "line":
                    tag = "err" if any(w in payload for w in ("Error", "ERROR", "Traceback", "失败", "❌")) else None
                    self._log(payload, tag)
                else:
                    self.running = False
                    self.proc = None
                    self.run_btn.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
                    self.status_var.set(f"完成（退出码 {payload}）" if payload == 0 else f"结束（退出码 {payload}）")
                    self._log(f"\n----- 进程结束，退出码 {payload} -----\n", "info")
        except queue.Empty:
            pass
        self.root.after(100, self._poll_log)

    def check_deps(self):
        """检查当前解释器是否已安装各工具所需第三方依赖。"""
        code = (
            "import importlib.util, sys\n"
            "mods = [('requests','playlist_check / IPTV_checker / Mac2M3u / maclist'),"
            "('aiohttp','Xtreamlist2M3u / Xtream2M3u'),"
            "('pytz','Xtreamlist2M3u'),"
            "('bs4','fstv'),('playwright','fstv'),"
            "('termcolor','transcribe'),('googletrans','transcribe'),"
            "('tqdm','IPTV_checker')]\n"
            "missing = []\n"
            "for m, who in mods:\n"
            "    ok = importlib.util.find_spec(m) is not None\n"
            "    print(('  OK      ' if ok else '  MISSING ') + m + '  (' + who + ')')\n"
            "    if not ok: missing.append(m)\n"
            "print('\\n全部就绪' if not missing else '\\n缺少: ' + ', '.join(missing) + '\\n请运行: pip install -r requirements.txt')\n"
        )
        py = self.python_var.get().strip() or sys.executable
        self._log(f"\n===== 依赖检查：{py} =====\n", "info")
        try:
            out = subprocess.check_output([py, "-c", code], text=True,
                                          encoding="utf-8", errors="replace",
                                          stderr=subprocess.STDOUT,
                                          env=self._child_env(),
                                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                                          if sys.platform == "win32" else 0)
            self._log(out)
        except Exception as e:
            self._log(f"检查失败：{e}\n", "err")

    def install_deps(self):
        """在当前选择的 Python 解释器中安装全部第三方依赖。"""
        if self.running:
            return
        py = self.python_var.get().strip() or sys.executable
        req = os.path.join(HERE, "requirements.txt")
        cmd = [py, "-m", "pip", "install", "-r", req]
        self._log(f"\n===== 安装依赖：{py} =====\n", "info")
        self._log("命令：" + " ".join(cmd) + "\n\n")
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        try:
            self.proc = subprocess.Popen(
                cmd, cwd=HERE, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env=self._child_env(), creationflags=creationflags,
            )
        except Exception as e:
            self._log(f"启动失败：{e}\n", "err")
            return
        self.running = True
        self.run_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_var.set("安装依赖中...")
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def stop_tool(self):
        if self.proc and self.running:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self._log("\n[已手动停止]\n", "err")

    def on_close(self):
        if self.running and self.proc:
            if not messagebox.askokcancel("退出", "任务仍在运行，确定终止并退出吗？"):
                return
            self.stop_tool()
        self.root.destroy()


def launch_gui(tab=None):
    root = tk.Tk()
    ToolGUI(root, selected_key=tab)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="love4vn IPTV 工具图形界面")
    parser.add_argument("tab", nargs="?", default=None, help="默认打开的工具 key 或脚本文件名")
    args = parser.parse_args()
    tab = args.tab
    if tab:
        tab = tab.replace("_gui.py", ".py").replace(".py", "")
        if tab not in [x["key"] for x in TOOLS]:
            for tool in TOOLS:
                if tool["script"].startswith(tab):
                    tab = tool["key"]
                    break
    launch_gui(tab)


if __name__ == "__main__":
    main()
