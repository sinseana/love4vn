#!/usr/bin/env python3
"""Unified M3U playlist checker and deduplicator.

Replaces the near-identical variants:
    IPTV_Playlist_Check.py, Live_check.py, Sport_check.py,
    Sport_check_fixed.py, Sport_check_v2.py, Time_sort.py, VTV_sort.py

Examples:
    python playlist_check.py --input CXT.m3u --output checked.m3u --skip-resolution-check
    python playlist_check.py --input CXT.m3u --output checked.m3u --min-resolution HD
"""
import argparse
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

import requests

ALLOWED_NAME_CHARS = re.compile(
    r"[^a-zA-Z0-9\u4e00-\u9fff\u3040-\u309f\u30a0-\u30ff\uac00-\ud7af"
    r"\u1100-\u11ff\u3130-\u318f\u0E00-\u0E7F\u0400-\u04FF ;]+"
)
RESOLUTION_RANK = {"SD": 1, "HD": 2, "FHD": 3, "4K": 4}
RESOLUTION_TAG_RE = re.compile(r"\s*\((?:4K|FHD|HD|SD)\)\s*$", re.I)
FFMPEG_AVAILABLE = bool(shutil.which("ffprobe") or shutil.which("ffmpeg"))


def classify_resolution(width, height):
    if not (100 <= width <= 10000 and 100 <= height <= 10000):
        return None
    if width >= 2560 or height >= 1440:
        return "4K"
    if width >= 1920 or height >= 1080:
        return "FHD"
    if width >= 1280 or height >= 720:
        return "HD"
    return "SD"


def is_channel_working(url, timeout=10):
    """Check availability with HEAD first, then streaming GET fallback."""
    try:
        response = requests.head(url, timeout=timeout, allow_redirects=True)
        if 200 <= response.status_code < 400:
            return True
        # Some streaming servers reject HEAD; retry with streaming GET.
        with requests.get(url, timeout=timeout, stream=True, allow_redirects=True) as response:
            return 200 <= response.status_code < 400
    except requests.RequestException:
        return False


def get_video_resolution(url, timeout=20):
    """Detect video resolution using ffprobe, falling back to ffmpeg."""
    if not FFMPEG_AVAILABLE:
        return None
    try:
        if shutil.which("ffprobe"):
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height", "-of", "csv=p=0", url],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
            )
            output = "".join(result.stdout.decode("utf-8", errors="replace").split())
            match = re.search(r"(\d+)x(\d+)", output)
            if match:
                return classify_resolution(int(match.group(1)), int(match.group(2)))

        if shutil.which("ffmpeg"):
            result = subprocess.run(
                ["ffmpeg", "-i", url, "-t", "2", "-hide_banner"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
            )
            output = result.stderr.decode("utf-8", errors="replace")
            match = re.search(r"Stream.*Video.*\s(\d{3,5})x(\d{3,5})", output)
            if match:
                return classify_resolution(int(match.group(1)), int(match.group(2)))
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return None
    return None


def clean_name(name):
    return ALLOWED_NAME_CHARS.sub("", name).strip()


def format_extinf(line):
    """Sanitize group-title and channel name without touching attribute values by accident."""
    group_match = re.search(r'group-title="([^"]*)"', line)
    if group_match:
        line = line.replace(group_match.group(0),
                            'group-title="' + clean_name(group_match.group(1)) + '"', 1)
    name_match = re.search(r"#EXTINF[^,]*,(.*)", line)
    if name_match:
        clean = clean_name(name_match.group(1))
        line = line[:name_match.start(1)] + clean
    return line


def parse_playlist(file_path):
    with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
        lines = [line.strip() for line in f if line.strip()]
    entries = []
    entry = []
    for line in lines:
        if line.startswith("#EXTINF"):
            if entry:
                entries.append(entry)
            entry = [format_extinf(line)]
        elif line:
            entry.append(line)
    if entry:
        entries.append(entry)
    # Drop section-only #EXTINF lines that have no URL (they break player parsing).
    return [e for e in entries if any(not l.startswith("#") for l in e)]


def remove_duplicates(entries):
    unique = []
    seen = set()
    for entry in entries:
        url = entry[-1].strip()
        if url not in seen:
            seen.add(url)
            unique.append(entry)
    return unique


def sort_entries(entries):
    return sorted(entries, key=lambda e: (e[0].split(",")[-1].strip().lower(), e[-1].strip()))


def check_and_filter_entries(entries, args):
    urls = [e[-1].strip() for e in entries]
    valid_entries = entries

    if not args.skip_url_check:
        print(f"Checking {len(urls)} URLs for availability...")
        with ThreadPoolExecutor(max_workers=args.url_workers) as executor:
            results = list(executor.map(lambda u: is_channel_working(u, args.url_timeout), urls))
        valid_entries = [e for e, ok in zip(entries, results) if ok]
        print(f"Valid channels: {len(valid_entries)}/{len(urls)}")

    if args.skip_resolution_check or not FFMPEG_AVAILABLE:
        if not args.skip_resolution_check:
            print("ffmpeg/ffprobe not found; skipping resolution check.")
        return valid_entries

    valid_urls = [e[-1].strip() for e in valid_entries]
    print(f"Checking resolutions for {len(valid_urls)} channels...")
    resolution_map = {}
    with ThreadPoolExecutor(max_workers=args.resolution_workers) as executor:
        futures = {executor.submit(get_video_resolution, u, args.resolution_timeout): u for u in valid_urls}
        for future in as_completed(futures):
            url = futures[future]
            try:
                res = future.result()
                if res:
                    resolution_map[url] = res
            except Exception:
                pass

    labelled = []
    for entry in valid_entries:
        url = entry[-1].strip()
        res = resolution_map.get(url)
        if res:
            name_match = re.search(r"#EXTINF[^,]*,(.*)", entry[0])
            if name_match:
                name = RESOLUTION_TAG_RE.sub("", name_match.group(1)).strip()
                entry = list(entry)
                entry[0] = entry[0][:name_match.start(1)] + f"{name} ({res})"
        if args.min_resolution:
            if not res or RESOLUTION_RANK.get(res, 0) < RESOLUTION_RANK[args.min_resolution]:
                continue
        labelled.append(entry)
    return labelled


def write_playlist(file_path, entries):
    with open(file_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("#EXTM3U\n")
        for entry in entries:
            f.write("\n".join(entry) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Unified IPTV playlist checker and deduplicator")
    parser.add_argument("-i", "--input", default="CXT.m3u", help="Input M3U playlist")
    parser.add_argument("-o", "--output", default="checked.m3u", help="Output M3U playlist")
    parser.add_argument("--url-timeout", type=float, default=10.0)
    parser.add_argument("--resolution-timeout", type=float, default=20.0)
    parser.add_argument("--url-workers", type=int, default=40)
    parser.add_argument("--resolution-workers", type=int, default=8)
    parser.add_argument("--skip-url-check", action="store_true", help="Only deduplicate/format, do not check URLs")
    parser.add_argument("--skip-resolution-check", action="store_true")
    parser.add_argument("--sort", action="store_true", help="Sort entries alphabetically")
    parser.add_argument("--min-resolution", choices=list(RESOLUTION_RANK), default=None)
    args = parser.parse_args()

    entries = parse_playlist(args.input)
    print(f"Parsed {len(entries)} entries from {args.input}")
    unique = remove_duplicates(entries)
    print(f"After deduplication: {len(unique)} entries")
    if args.sort:
        unique = sort_entries(unique)
    valid = check_and_filter_entries(unique, args)
    write_playlist(args.output, valid)
    print(f"Saved {len(valid)} channels to {args.output}")


if __name__ == "__main__":
    main()
