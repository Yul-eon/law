#!/usr/bin/env python3
"""네이버 블로그 RSS에서 최신 글을 읽어 posts.json 으로 저장합니다. (표준 라이브러리만 사용)"""
import html, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

BLOG_ID = os.environ.get("BLOG_ID", "goodluck-withus")
RSS_URL = f"https://rss.blog.naver.com/{BLOG_ID}.xml"
COUNT = int(os.environ.get("POST_COUNT", "3"))
OUT = os.environ.get("OUT_FILE", "posts.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; blog-sync/1.0)"}


def get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def clean_text(raw, limit=110):
    t = re.sub(r"<[^>]+>", " ", raw or "")
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return t if len(t) <= limit else t[:limit].rstrip() + "…"


def first_image(raw):
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', raw or "", re.I)
    return html.unescape(m.group(1)) if m else ""


def og_image(log_no):
    for url in (f"https://m.blog.naver.com/{BLOG_ID}/{log_no}",
                f"https://blog.naver.com/PostView.naver?blogId={BLOG_ID}&logNo={log_no}"):
        try:
            page = get(url)
            m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', page, re.I) \
                or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', page, re.I)
            if m:
                return html.unescape(m.group(1))
        except Exception as e:  # noqa
            print("og:image 실패:", url, e, file=sys.stderr)
    return ""


def main():
    xml_text = open(os.environ["RSS_FILE"], encoding="utf-8").read() if os.environ.get("RSS_FILE") else get(RSS_URL)
    root = ET.fromstring(xml_text)
    posts = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        m = re.search(r"/(\d{6,})", link)
        if not m:
            continue
        log_no = m.group(1)
        desc = item.findtext("description") or ""
        img = first_image(desc) or (og_image(log_no) if not os.environ.get("RSS_FILE") else "")
        try:
            date = parsedate_to_datetime(item.findtext("pubDate")).strftime("%Y.%m.%d")
        except Exception:
            date = ""
        posts.append({
            "title": clean_text(item.findtext("title"), 120),
            "link": f"https://blog.naver.com/{BLOG_ID}/{log_no}",
            "date": date,
            "summary": clean_text(desc),
            "image": img,
        })
        if len(posts) >= COUNT:
            break
    if not posts:
        print("글을 찾지 못해 posts.json 을 건드리지 않습니다.", file=sys.stderr)
        sys.exit(1)
    new = json.dumps({"updated": datetime.now().strftime("%Y-%m-%d"), "posts": posts}, ensure_ascii=False, indent=2) + "\n"
    old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    # 날짜(updated)만 달라진 경우는 커밋하지 않도록 posts만 비교
    try:
        same = json.loads(old).get("posts") == posts
    except Exception:
        same = False
    if not same:
        open(OUT, "w", encoding="utf-8").write(new)
        print("posts.json 갱신:", len(posts), "개")
    else:
        print("변경 없음")


if __name__ == "__main__":
    main()
