#!/usr/bin/env python3
"""以图形界面打开「单个 Xtream 链接转 M3U」工具。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from love4vn_gui import launch_gui

if __name__ == "__main__":
    launch_gui("Xtream2M3u")
