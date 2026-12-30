#!/usr/bin/env python3
"""以图形界面打开「多源 EPG / M3U 汇总」工具。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from love4vn_gui import launch_gui

if __name__ == "__main__":
    launch_gui("M3U_list")
