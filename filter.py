#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""IPTV 直播源处理：拉取(带重试) -> 过滤分类 -> 清洗 -> 按模板过滤并排序 -> 写入 output/

模板：央视 CCTV1~17（含 CCTV5+）+ 32 个省级卫视，模板外的频道全部去除。
每个源同时输出 txt（TVBox 用）和 m3u（带分组信息，通用播放器用）两种格式，
结果文件直接写在脚本所在目录（即仓库主目录）。
仅用标准库，可直接运行: python filter.py
"""
import logging
import re
import sys
import time
import urllib.request
from pathlib import Path

# ==================== 配置 ====================
BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR  # 结果文件直接放在仓库主目录

REQUEST_TIMEOUT = 30  # 单次请求超时（秒）
FETCH_RETRIES = 3     # 每个地址的最大尝试次数
RETRY_DELAY = 2       # 重试间隔基数（秒），第 n 次重试等待 n * RETRY_DELAY
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

SOURCES = [
    {
        "name": "源1 央视+卫视",
        "urls": ["http://8.138.7.223/live.txt"],
        "keep": ["央视", "卫视"],
        "out": "live_cctv_ws.txt",
    },
    {
        "name": "源2 IPV4+组播",
        "urls": [
            "https://cdn.jsdelivr.net/gh/Supprise0901/TVBox_live/live.txt",
            "https://raw.githubusercontent.com/Supprise0901/TVBox_live/master/live.txt",
            "https://raw.githubusercontent.com/Supprise0901/TVBox_live/main/live.txt",
        ],
        "keep": ["ipv4", "组播"],
        "out": "live_ipv4_multicast.txt",
    },
]

# ==================== 频道模板 ====================
# 只保留以下频道并按此顺序排列，模板外的频道全部去除
CCTV_LIST = [
    "CCTV1", "CCTV2", "CCTV3", "CCTV4", "CCTV5", "CCTV5+", "CCTV6", "CCTV7",
    "CCTV8", "CCTV9", "CCTV10", "CCTV11", "CCTV12", "CCTV13", "CCTV14",
    "CCTV15", "CCTV16", "CCTV17",
]
# 卫视按省份顺序（上海东方 -> 东方卫视，福建东南 -> 东南卫视）
WS_TEMPLATE = [
    "北京卫视", "天津卫视", "河北卫视", "山西卫视", "内蒙古卫视", "辽宁卫视",
    "吉林卫视", "黑龙江卫视", "东方卫视", "江苏卫视", "浙江卫视", "安徽卫视",
    "东南卫视", "江西卫视", "山东卫视", "河南卫视", "湖北卫视", "湖南卫视",
    "广东卫视", "深圳卫视", "广西卫视", "海南卫视", "重庆卫视", "四川卫视",
    "贵州卫视", "云南卫视", "西藏卫视", "陕西卫视", "甘肃卫视", "青海卫视",
    "宁夏卫视", "新疆卫视",
]
RANK = {name: (0, i) for i, name in enumerate(CCTV_LIST)}
RANK.update({name: (1, i) for i, name in enumerate(WS_TEMPLATE)})

# ==================== 频道名归一化 ====================
# CCTV 后缀中的节目类型词（CCTV1综合 -> CCTV1）；只处理 CCTV 开头的名字
CCTV_SUFFIX_RE = re.compile(
    r"(综合|财经|综艺|中文国际|体育赛事|体育|电影|国防军事|电视剧|纪录|科教|戏曲"
    r"|社会与法|少儿|音乐|农业农村|奥林匹克|新闻)$"
)
# 清晰度等修饰词后缀（湖南卫视高清 -> 湖南卫视）
DECOR_RE = re.compile(r"(超高清[48]K|[48]K超高清|超清|高清|标清|蓝光|FHD|HDR)$", re.I)
CCTV_NUM_RE = re.compile(r"(?i)CCTV\s*[-_.]?\s*(\d{1,2})\s*(\+)?")

log = logging.getLogger("filter")


# ==================== 网络拉取 ====================
def decode_text(raw):
    """按常见编码解码，失败时降级为替换模式"""
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def fetch_text(urls):
    """依次尝试多个地址，单个地址失败自动重试；返回 (最终地址, 文本)。

    全部失败时抛出 RuntimeError。
    """
    last_err = None
    for url in urls:
        for attempt in range(1, FETCH_RETRIES + 1):
            try:
                req = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                    raw = resp.read()
                if not raw.strip():
                    raise ValueError("响应内容为空")
                return url, decode_text(raw)
            except Exception as exc:
                last_err = exc
                log.warning("拉取失败(%d/%d) %s -> %s",
                            attempt, FETCH_RETRIES, url, exc)
                if attempt < FETCH_RETRIES:
                    time.sleep(RETRY_DELAY * attempt)
    raise RuntimeError(f"所有地址均拉取失败，最后一次错误: {last_err}")


# ==================== 清洗与解析 ====================
def normalize_name(name):
    """统一频道名写法：cctv-2 -> CCTV2，CCTV1综合 -> CCTV1，湖南卫视高清 -> 湖南卫视"""
    n = name.strip()
    n = CCTV_NUM_RE.sub(
        lambda m: "CCTV" + m.group(1) + ("+" if m.group(2) else ""), n
    )
    if re.match(r"(?i)^CCTV\d{1,2}\+?", n):
        n = CCTV_SUFFIX_RE.sub("", n)
    n = DECOR_RE.sub("", n)
    return n.strip() or name.strip()


def clean_line(line):
    """清洗单行：全角逗号转半角、去空白、剔除无链接的行"""
    line = line.replace("，", ",").strip()
    if not line or "," not in line:
        return None
    name, url = line.split(",", 1)
    name, url = name.strip(), url.strip()
    if not name or not url or "://" not in url:
        return None
    return f"{name},{url}"


def parse_categories(text, keep_keywords):
    """按 #genre# 分块解析，只保留命中关键词的分类；块内按整行去重"""
    kws = [k.lower() for k in keep_keywords]
    blocks, current, seen = [], None, set()
    for raw in text.splitlines():
        line = raw.replace("，", ",").strip()
        if not line:
            continue
        if line.endswith("#genre#"):
            title = line.split(",", 1)[0].strip()
            if any(k in title.lower() for k in kws):
                current = [f"{title},#genre#", []]
                blocks.append(current)
                seen = set()
            else:
                current = None
        elif current is not None:
            cleaned = clean_line(line)
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                current[1].append(cleaned)
    return blocks


def render(blocks):
    """按模板过滤（模板外去除）-> 统一命名 -> 按模板顺序排序。

    返回 (txt 文本, m3u 文本, 保留条数)；m3u 带 group-title 分组。
    """
    txt_lines, m3u_lines, kept_total = [], ["#EXTM3U"], 0
    for header, lines in blocks:
        title = header.split(",")[0]
        txt_lines.append(header)
        kept, seen = [], set()
        for line in lines:
            name, url = line.split(",", 1)
            canon = normalize_name(name)
            if canon not in RANK:
                continue
            new_line = f"{canon},{url}"
            if new_line not in seen:
                seen.add(new_line)
                kept.append((RANK[canon], new_line))
        kept.sort(key=lambda t: t[0])
        for _, new_line in kept:
            name, url = new_line.split(",", 1)
            txt_lines.append(new_line)
            m3u_lines.append(
                f'#EXTINF:-1 tvg-name="{name}" group-title="{title}",{name}'
            )
            m3u_lines.append(url)
        txt_lines.append("")
        kept_total += len(kept)
    txt = "\n".join(txt_lines).rstrip() + "\n"
    m3u = "\n".join(m3u_lines) + "\n"
    return txt, m3u, kept_total


# ==================== 主流程 ====================
def process_source(src):
    """处理单个源，成功返回 True，失败记录日志并返回 False"""
    log.info("== %s ==", src["name"])
    try:
        url, text = fetch_text(src["urls"])
    except RuntimeError as exc:
        log.error("[%s] %s", src["name"], exc)
        return False
    log.info("已拉取: %s", url)

    blocks = parse_categories(text, src["keep"])
    if not blocks:
        log.error("[%s] 未匹配到任何分类，请检查 keep 关键词: %s",
                  src["name"], src["keep"])
        return False
    for header, lines in blocks:
        log.info("保留分类 %s: 原始 %d 条", header.split(",")[0], len(lines))

    text_out, m3u_out, kept_total = render(blocks)
    out_path = OUT_DIR / src["out"]
    out_path.write_text(text_out, encoding="utf-8")
    m3u_path = OUT_DIR / src["out"].replace(".txt", ".m3u")
    m3u_path.write_text(m3u_out, encoding="utf-8")
    log.info("已生成 %s + %s (模板内 %d 条)",
             out_path.name, m3u_path.name, kept_total)
    return True


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)-5s %(message)s",
                        datefmt="%H:%M:%S")

    OUT_DIR.mkdir(exist_ok=True)
    failed = [src["name"] for src in SOURCES if not process_source(src)]
    if failed:
        raise SystemExit(f"以下源处理失败: {', '.join(failed)}")
    log.info("全部源处理完成")


if __name__ == "__main__":
    main()
