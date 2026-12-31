#!/usr/bin/env python3
"""Weekly cloud updater for ScreenWeekly (index.html).

Fetches live rankings from Metacritic and Broadway Scorecard, preserves existing
entries (never changing `ek` or `t` of titles already on the list), calls Gemini
only for newly entering titles to draft Traditional Chinese & English summaries,
rewrites only the data sections of `index.html`, and validates with `node tools/check.js`.
"""

import argparse
import datetime as dt
import html as html_lib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = ROOT / "index.html"
CHECK_JS = ROOT / "tools" / "check.js"

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
MC = "https://www.metacritic.com/"
BS = "https://broadwayscorecard.com/show/"
MI = "https://www.metacritic.com/a/img/resize/"
MQ = "?auto=webp&fit=crop&height=675&width=1200"
BI = "https://broadwayscorecard.com/images/shows/"

MONTH_EN = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def fetch_url(url: str, timeout: int = 30, retries: int = 3) -> str:
    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept-Language": "en-US,en;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            last_err = e
            # Fallback to curl (handles TLS/proxy quirks better than older Python LibreSSL)
            try:
                proc = subprocess.run(
                    [
                        "curl", "-sSfL", "--max-time", str(timeout),
                        "-A", UA,
                        "-H", "Accept-Language: en-US,en;q=0.9",
                        url,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=timeout + 5,
                )
                if proc.returncode == 0 and proc.stdout:
                    return proc.stdout
            except Exception:
                pass
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last_err


def decode_nuxt(arr):
    memo = {}

    def rev(idx, depth=0):
        if depth > 12:
            return None
        if isinstance(idx, int) and 0 <= idx < len(arr):
            if idx in memo:
                return memo[idx]
            val = arr[idx]
            if isinstance(val, list):
                if (
                    len(val) == 2
                    and isinstance(val[0], str)
                    and val[0] in ("Reactive", "ShallowReactive", "Ref", "ShallowRef")
                ):
                    res = rev(val[1], depth + 1)
                    memo[idx] = res
                    return res
                res = [rev(x, depth + 1) if isinstance(x, int) else x for x in val]
                memo[idx] = res
                return res
            if isinstance(val, dict):
                res = {}
                memo[idx] = res
                for k, v in val.items():
                    res[k] = rev(v, depth + 1) if isinstance(v, int) else v
                return res
            memo[idx] = val
            return val
        return idx

    return rev


def parse_mc_browse(html_text: str):
    m = re.search(r'<script[^>]+id="__NUXT_DATA__"[^>]*>([\s\S]*?)</script>', html_text)
    if not m:
        return []
    arr = json.loads(m.group(1))
    rev = decode_nuxt(arr)
    items, seen = [], set()
    for i, el in enumerate(arr):
        if isinstance(el, dict) and "title" in el and "slug" in el and "criticScoreSummary" in el:
            obj = rev(i)
            slug = obj.get("slug")
            if not slug or slug in seen:
                continue
            seen.add(slug)
            cs = obj.get("criticScoreSummary") or {}
            if not isinstance(cs, dict):
                cs = {}
            items.append({
                "title": obj.get("title") or "",
                "slug": slug,
                "releaseDate": obj.get("releaseDate") or "",
                "score": cs.get("score") or 0,
                "reviewCount": cs.get("reviewCount") or 0,
                "seasonNumber": obj.get("seasonNumber"),
            })
    return items


def parse_bs_shows(html_text: str):
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"([\s\S]*?)"\]\)', html_text)
    joined = ""
    for c in chunks:
        try:
            joined += json.loads('"' + c + '"')
        except Exception:
            joined += c
    decoder = json.JSONDecoder()
    shows, seen = [], set()
    for m in re.finditer(r'"shows":\[', joined):
        try:
            arr, _ = decoder.raw_decode(joined, m.end() - 1)
        except Exception:
            continue
        if isinstance(arr, list):
            for o in arr:
                if isinstance(o, dict) and "slug" in o and o["slug"] not in seen:
                    seen.add(o["slug"])
                    shows.append(o)
    return shows


def fetch_mc_detail(url: str) -> dict:
    s = fetch_url(url)
    og = (
        re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', s)
        or re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', s)
    )
    desc = re.search(r'name="description" content="([^"]+)"', s)
    ms = re.findall(r'title="Metascore (\d+)', s)
    ms_c = re.findall(r"Based on ([\d,]+) Critic Reviews", s)
    us = re.findall(r'title="User score ([\d.]+)', s)
    us_c = re.findall(r"Based on ([\d,]+) User Ratings", s)
    quotes = []
    m = re.search(r'<script[^>]+id="__NUXT_DATA__"[^>]*>([\s\S]*?)</script>', s)
    if m:
        arr = json.loads(m.group(1))
        seen_q = set()
        for el in arr:
            if isinstance(el, dict) and "quote" in el and "score" in el:
                q = arr[el["quote"]] if isinstance(el["quote"], int) else el["quote"]
                sc = arr[el["score"]] if isinstance(el["score"], int) else el["score"]
                pub = (
                    arr[el.get("publicationName")]
                    if isinstance(el.get("publicationName"), int)
                    else el.get("publicationName")
                )
                if isinstance(q, str) and len(q) > 20 and q not in seen_q:
                    seen_q.add(q)
                    quotes.append({"score": sc, "publication": pub, "quote": q[:280]})
    return {
        "ogImage": html_lib.unescape(og.group(1)) if og else "",
        "description": html_lib.unescape(desc.group(1)) if desc else "",
        "metascore": ms[0] if ms else None,
        "criticReviews": ms_c[0].replace(",", "") if ms_c else None,
        "userScore": us[0] if us else None,
        "userRatings": us_c[0].replace(",", "") if us_c else None,
        "quotes": quotes[:10],
    }


def fetch_tmdb_id(kind: str, title: str, year: str = "") -> tuple[str, str]:
    clean = re.sub(r"\s*\(\d{4}\)$", "", title).strip()
    url = f"https://www.themoviedb.org/search/{kind}?query={urllib.parse.quote_plus(clean)}"
    try:
        s = fetch_url(url)
    except Exception:
        return "", ""
    candidates = []
    seen = set()
    for m in re.finditer(rf'href="/{kind}/(\d+)[^"]*"[^>]*>([\s\S]*?)</a>', s):
        tid = m.group(1)
        if tid in seen:
            continue
        seen.add(tid)
        txt = html_lib.unescape(re.sub(r"<[^>]+>", " ", m.group(2))).strip()
        ctx = html_lib.unescape(re.sub(r"<[^>]+>", " ", s[m.end():m.end() + 220]))
        if txt:
            candidates.append((tid, txt, ctx))
    if not candidates:
        return "", ""
    if year:
        for tid, txt, ctx in candidates:
            if year in ctx:
                return f"tmdb:{kind}:{tid}", f"https://www.themoviedb.org/{kind}/{tid}"
    tid = candidates[0][0]
    return f"tmdb:{kind}:{tid}", f"https://www.themoviedb.org/{kind}/{tid}"


def fetch_wikidata_musical_id(title: str) -> str:
    url = (
        "https://www.wikidata.org/w/api.php?action=wbsearchentities"
        f"&search={urllib.parse.quote_plus(title)}&language=en&format=json&limit=5"
    )
    try:
        data = json.loads(fetch_url(url))
    except Exception:
        return ""
    for item in data.get("search", []):
        desc = (item.get("description") or "").lower()
        if "musical" in desc or "rock opera" in desc or "stage" in desc:
            return f"wd:{item['id']}"
    return ""


def months_ago(d: dt.date, months: int) -> dt.date:
    y, m = d.year, d.month - months
    while m <= 0:
        m += 12
        y -= 1
    for day in (d.day, 28):
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    return dt.date(y, m, 28)


def load_existing_data() -> dict:
    """Use Node.js to evaluate index.html's script block safely and extract D."""
    node_code = r"""
const fs = require('fs');
const html = fs.readFileSync(process.argv[1], 'utf8');
const m = html.match(/<script>\n(\{[\s\S]*?)\n<\/script>/);
if (!m) { console.error('No script block'); process.exit(1); }
const el = () => ({ textContent: '', innerHTML: '', hidden: false, dataset: {}, options: [], setAttribute() {}, addEventListener() {}, scrollIntoView() {}, blur() {}, removeAttribute() {}, classList: { toggle() {}, add() {}, remove() {}, contains() { return false } }, querySelector() { return null } });
const sandbox = {
  document: { documentElement: { dataset: {} }, title: '', getElementById: () => el(), querySelector: () => el(), querySelectorAll: () => [] },
  location: { hash: '', protocol: 'file:', hostname: '' }, navigator: { userAgent: '' },
  localStorage: { getItem: () => null, setItem() {} }, matchMedia: () => ({ matches: false }),
  addEventListener() {}, window: {}
};
const run = new Function(...Object.keys(sandbox), m[1].replace(/\}\s*$/, ';return {D, WEEK};}'));
const res = run(...Object.values(sandbox));
process.stdout.write(JSON.stringify(res));
"""
    proc = subprocess.run(
        ["node", "-e", node_code, str(INDEX_PATH)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def extract_mc_slug(url: str) -> str:
    m = re.search(r"metacritic\.com/(?:movie|tv)/([^/]+)/", url or "")
    return m.group(1) if m else ""


def extract_bs_slug(url: str) -> str:
    m = re.search(r"broadwayscorecard\.com/show/([^/?#]+)", url or "")
    return m.group(1) if m else ""


def call_gemini_for_new_items(new_items: list[dict]) -> dict[str, dict]:
    """Generate Traditional Chinese + English metadata for newly entering items."""
    if not new_items:
        return {}
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            f"Found {len(new_items)} new item(s) requiring copy generation, but GEMINI_API_KEY is not set."
        )
    from google import genai
    from google.genai import types

    model = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"
    client = genai.Client(api_key=api_key)

    prompt = (
        "你是影窗 ScreenWeekly 的編輯。請根據以下從 Metacritic / Broadway Scorecard 抓到的真實資料，"
        "為每部新進榜作品撰寫繁體中文與英文欄位。\n"
        "嚴格規則：\n"
        "1. 所有中文一律使用**繁體中文**；沒有通行中文譯名的片名/劇名請加「（暫譯）」。\n"
        "2. 影評要點（r 與 re）必須用自己的話概括，絕不直接引用原文句子；保留多數意見與少數保留意見。\n"
        "3. 僅根據提供的事實撰寫，沒提供的細節絕不編造。\n"
        "4. 劇集 `t` 若是特定季數請保持 `原名 · Season N` 格式（若輸入已含季數照用）；電影與音樂劇直接用原名。\n"
        "5. `m` / `me` 格式參考：\n"
        "   - 電影：`2026 · 美國 · 劇情 · 導演 XXX` / `2026 · USA · Drama · Dir. XXX`\n"
        "   - 劇集：`Netflix · 10 月 1 日首播 · 主創 XXX` / `Netflix · Premiered Oct 1 · Created by XXX`\n"
        "   - 音樂劇：`百老匯 XXX Theatre · 新創 · 2026-04-20 開演` / `Broadway, XXX Theatre · New musical · Opened 2026-04-20`\n"
        "6. `n` / `ne` 寫上映/播出/閉幕狀態；已閉幕音樂劇務必寫「已於 YYYY 年 M 月 D 日閉幕。」與 `Closed on Mon D, YYYY.`。\n"
        "7. 僅對劇集填 `p`（美國流媒體平台代碼陣列，只允許 `netflix`、`apple`、`disney`、`paramount`，都不在就填 `[]`）。\n"
        "8. 輸出純 JSON 物件，key 是每個輸入項目的 `key`，value 包含：`t`, `z`, `m`, `me`, `pz`, `pe`, `r`, `re`, `n`, `ne`, `p`（劇集可選）。\n\n"
        "輸入作品資料：\n"
        + json.dumps(new_items, ensure_ascii=False, indent=2)
    )

    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.3,
        ),
    )
    text = (resp.text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    return json.loads(text)


def js_str(s: str) -> str:
    """Encode string as single-quoted JS string literal matching index.html style."""
    s = str(s)
    s = (
        s.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("\r", "")
        .replace("\n", " ")
        .replace("\u2019", "\\u2019")
        .replace("\u201c", "\\u201c")
        .replace("\u201d", "\\u201d")
    )
    return f"'{s}'"


def js_url_expr(url: str, prefix: str, const_name: str, suffix: str = "", suffix_name: str = "") -> str:
    if not url:
        return "''"
    if url.startswith(prefix):
        rest = url[len(prefix):]
        if suffix and rest.endswith(suffix):
            rest = rest[:-len(suffix)]
            return f"{const_name}+{js_str(rest)}+{suffix_name}"
        return f"{const_name}+{js_str(rest)}"
    return js_str(url)


def format_d_item(item: dict, kind: str) -> str:
    parts = []
    if item.get("ek"):
        parts.append(f"ek:{js_str(item['ek'])}")
    parts.append(f"t:{js_str(item['t'])}")
    parts.append(f"z:{js_str(item['z'])}")
    parts.append(f"m:{js_str(item['m'])}")
    s_arr = ",".join(f"[{js_str(a[0])},{js_str(a[1])}]" for a in item["s"])
    parts.append(f"s:[{s_arr}]")
    parts.append(f"pz:{js_str(item['pz'])}")
    parts.append(f"pe:{js_str(item['pe'])}")
    parts.append(f"r:{js_str(item['r'])}")
    parts.append(f"n:{js_str(item['n'])}")
    u = item.get("u") or item.get("rv") or ""
    if kind in ("movies", "tv"):
        parts.append(f"u:{js_url_expr(u, MC, 'MC')}")
    else:
        parts.append(f"u:{js_url_expr(u, BS, 'BS')}")
    if item.get("ul"):
        parts.append(f"ul:{js_str(item['ul'])}")
    return "{" + ",".join(parts) + "}"


def format_x_item(item: dict, kind: str) -> str:
    img = item.get("img") or ""
    if kind in ("movies", "tv"):
        img_expr = js_url_expr(img, MI, "MI", MQ, "MQ")
        rv_expr = js_url_expr(item.get("rv") or "", MC, "MC")
    else:
        img_expr = js_url_expr(img, BI, "BI")
        rv_expr = js_url_expr(item.get("rv") or "", BS, "BS")
    return f"[{img_expr},{js_str(item.get('o') or '')},{js_str(item.get('ol') or '')},{rv_expr}]"


def format_en_item(item: dict) -> str:
    return f"[{js_str(item['me'])},{js_str(item['re'])},{js_str(item['ne'])}]"


def format_extra_item(item: dict) -> str:
    parts = []
    if item.get("ek"):
        parts.append(f"ek:{js_str(item['ek'])}")
    parts.append(f"t:{js_str(item['t'])}")
    parts.append(f"z:{js_str(item['z'])}")
    parts.append(f"m:{js_str(item['m'])}")
    parts.append(f"me:{js_str(item['me'])}")
    s_arr = ",".join(f"[{js_str(a[0])},{js_str(a[1])}]" for a in item["s"])
    parts.append(f"s:[{s_arr}]")
    parts.append(f"pz:{js_str(item['pz'])}")
    parts.append(f"pe:{js_str(item['pe'])}")
    parts.append(f"r:{js_str(item['r'])}")
    parts.append(f"re:{js_str(item['re'])}")
    parts.append(f"img:{js_str(item.get('img') or '')}")
    rv = item.get("rv") or ""
    rv_expr = js_url_expr(rv, "https://www.metacritic.com/tv/", "MCT")
    parts.append(f"rv:{rv_expr}")
    p_arr = ",".join(js_str(x) for x in item.get("p", []))
    parts.append(f"p:[{p_arr}]")
    return "{" + ",".join(parts) + "}"


def fmt_date_zh(d: dt.date) -> str:
    return f"{d.month} 月 {d.day} 日"


def fmt_date_en(d: dt.date) -> str:
    return f"{MONTH_EN[d.month]} {d.day}"


def fmt_full_zh(d: dt.date) -> str:
    return f"{d.year} 年 {d.month} 月 {d.day} 日"


def fmt_full_en(d: dt.date) -> str:
    return f"{MONTH_EN[d.month]} {d.day}, {d.year}"


def build_excluded_sentence(excl_rev: list, excl_tie: list, min_revs: int, kind: str) -> tuple[str, str]:
    rev_word = "影評" if kind == "movies" else "劇評"
    zh_parts, en_parts = [], []
    if excl_rev:
        items_zh = "、".join(f"{x['title']}（{x['score']} 分，{x['reviewCount']} 篇）" for x in excl_rev)
        items_en = ", ".join(f"{x['title']} ({x['score']}, {x['reviewCount']} reviews)" for x in excl_rev)
        zh_parts.append(f"本週因{rev_word}不足 {min_revs} 篇而未入選：{items_zh}")
        en_parts.append(f"Left out this week for having fewer than {min_revs} reviews: {items_en}")
    if excl_tie:
        items_zh = "、".join(f"{x['title']}（{x['score']} 分，{x['reviewCount']} 篇）" for x in excl_tie)
        items_en = ", ".join(f"{x['title']} ({x['score']}, {x['reviewCount']} reviews)" for x in excl_tie)
        zh_parts.append(f"因同分比較{rev_word}數而落選：{items_zh}")
        en_parts.append(f"on the tie-break: {items_en}" if en_parts else f"Left out this week on the tie-break: {items_en}")
    if not zh_parts:
        return (
            f"本週無作品因{rev_word}數不足或同分而落選。",
            "No titles were left out this week for review count or tie-breaks.",
        )
    return "；".join(zh_parts) + "。", "; ".join(en_parts) + "."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Fetch and preview changes without writing index.html")
    args = parser.parse_args()

    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    iso = today.isocalendar()
    week_year, week_num = iso.year, iso.week
    cutoff_6m = months_ago(today, 6)
    cutoff_12m = months_ago(today, 12)
    years_6m = sorted({cutoff_6m.year, today.year}, reverse=True)
    years_12m = sorted({cutoff_12m.year, today.year}, reverse=True)

    print(f"[ScreenWeekly] Date={today} (ISO {week_year} W{week_num}), 6m>={cutoff_6m}, 12m>={cutoff_12m}")

    existing = load_existing_data()
    D_old = existing["D"]

    # Index existing items by slug and lowercase title
    old_movies = {}
    for it in D_old["movies"]["items"]:
        sl = extract_mc_slug(it.get("rv") or it.get("u") or "")
        if sl:
            old_movies[sl] = it
        old_movies[it["t"].lower()] = it

    old_tv = {}
    for it in D_old["tv"]["items"] + (D_old["tv"].get("extra") or []):
        sl = extract_mc_slug(it.get("rv") or it.get("u") or "")
        if sl:
            old_tv[sl] = it
        old_tv[it["t"].lower()] = it

    old_mus = {}
    for it in D_old["musicals"]["items"]:
        sl = extract_bs_slug(it.get("rv") or it.get("u") or "")
        if sl:
            old_mus[sl] = it
        old_mus[it["t"].lower()] = it

    # 1. Fetch Metacritic Movies
    movies_by_slug = {}
    for yr in years_6m:
        for page in (1, 2):
            url = f"https://www.metacritic.com/browse/movie/all/all/{yr}/?page={page}"
            try:
                for it in parse_mc_browse(fetch_url(url)):
                    movies_by_slug.setdefault(it["slug"], it)
            except Exception as e:
                print(f"[warn] movies {yr} p{page}: {e}", file=sys.stderr)
    m_win = [x for x in movies_by_slug.values() if cutoff_6m.isoformat() <= x["releaseDate"] <= today.isoformat()]
    m_win.sort(key=lambda x: (-x["score"], -x["reviewCount"], x["title"]))
    m_qual = [x for x in m_win if x["reviewCount"] >= 15]
    if len(m_qual) < 10:
        raise RuntimeError(f"Only {len(m_qual)} qualifying movies fetched (need 10); aborting to avoid corrupting index.html.")
    m_top = m_qual[:10]
    m_10_score = m_top[9]["score"]
    m_excl_rev = [x for x in m_win if x["reviewCount"] < 15 and x["score"] >= m_10_score]
    m_excl_tie = [x for x in m_qual[10:] if x["score"] == m_10_score]

    # 2. Fetch Metacritic TV
    tv_by_slug = {}
    for yr in years_6m:
        for page in (1, 2):
            url = f"https://www.metacritic.com/browse/tv/all/all/{yr}/metascore/?page={page}"
            try:
                for it in parse_mc_browse(fetch_url(url)):
                    tv_by_slug.setdefault(it["slug"], it)
            except Exception as e:
                print(f"[warn] tv {yr} p{page}: {e}", file=sys.stderr)
    t_win = [x for x in tv_by_slug.values() if cutoff_6m.isoformat() <= x["releaseDate"] <= today.isoformat()]
    t_win.sort(key=lambda x: (-x["score"], -x["reviewCount"], x["title"]))
    t_qual = [x for x in t_win if x["reviewCount"] >= 8]
    if len(t_qual) < 10:
        raise RuntimeError(f"Only {len(t_qual)} qualifying TV shows fetched (need 10); aborting.")
    t_top = t_qual[:10]
    t_10_score = t_top[9]["score"]
    t_excl_rev = [x for x in t_win if x["reviewCount"] < 8 and x["score"] >= t_10_score]
    t_excl_tie = [x for x in t_qual[10:] if x["score"] == t_10_score]

    # 3. Fetch Metacritic TV platform lists (current calendar year)
    plat_map: dict[str, list[str]] = {}
    plat_raw: dict[str, list[dict]] = {}
    for code, slug in [("netflix", "netflix"), ("apple", "apple-tv-plus"), ("disney", "disney-plus"), ("paramount", "paramount-plus")]:
        url = f"https://www.metacritic.com/browse/tv/{slug}/all/{today.year}/metascore/"
        try:
            items = parse_mc_browse(fetch_url(url))[:10]
            plat_raw[code] = items
            for it in items:
                plat_map.setdefault(it["slug"], [])
                if code not in plat_map[it["slug"]]:
                    plat_map[it["slug"]].append(code)
        except Exception as e:
            print(f"[warn] platform {code}: {e}", file=sys.stderr)
            plat_raw[code] = []

    # 4. Fetch Broadway Scorecard Musicals
    bs_by_slug = {}
    for yr in years_12m:
        for kind in ("new-broadway-shows", "new-west-end-shows"):
            url = f"https://broadwayscorecard.com/browse/{kind}-{yr}"
            try:
                for o in parse_bs_shows(fetch_url(url)):
                    if o.get("slug") and o["slug"] not in bs_by_slug:
                        bs_by_slug[o["slug"]] = o
            except Exception as e:
                print(f"[warn] bs {kind}-{yr}: {e}", file=sys.stderr)
    mus_list = []
    for o in bs_by_slug.values():
        if o.get("type") != "musical" or o.get("category") not in ("broadway", "west-end"):
            continue
        op = o.get("openingDate") or ""
        if not (cutoff_12m.isoformat() <= op <= today.isoformat()):
            continue
        cs = o.get("criticScore") or {}
        if not isinstance(cs, dict) or cs.get("score") is None or (cs.get("reviewCount") or 0) < 5:
            continue
        mus_list.append({
            "title": o.get("title") or "",
            "slug": o["slug"],
            "category": o["category"],
            "venue": o.get("venue") or "",
            "isRevival": bool(o.get("isRevival")),
            "openingDate": op,
            "closingDate": o.get("closingDate") or "",
            "status": o.get("status") or "",
            "score": round(cs["score"]),
            "scoreExact": cs["score"],
            "reviewCount": cs["reviewCount"],
            "poster": (o.get("images") or {}).get("poster") or "",
        })
    mus_list.sort(key=lambda x: (-x["score"], -x["reviewCount"], -x["scoreExact"]))
    mus_dedup, seen_mt = [], set()
    for m_it in mus_list:
        k = m_it["title"].strip().lower()
        if k in seen_mt:
            continue
        seen_mt.add(k)
        mus_dedup.append(m_it)
    if len(mus_dedup) < 10:
        raise RuntimeError(f"Only {len(mus_dedup)} qualifying musicals fetched (need 10); aborting.")
    mus_top = mus_dedup[:10]

    # Assemble updated lists and collect brand-new items for Gemini
    gemini_queue = []

    def build_movie_entry(src: dict) -> dict:
        old = old_movies.get(src["slug"]) or old_movies.get(src["title"].lower())
        new_s0 = [str(src["score"]), f"Metascore · {src['reviewCount']} 篇影評"]
        if old:
            entry = dict(old)
            old_s0 = entry["s"][0] if entry.get("s") else ["", ""]
            entry["s"] = list(entry.get("s") or [new_s0])
            entry["s"][0] = new_s0
            if old_s0 != new_s0:
                try:
                    det = fetch_mc_detail(f"{MC}movie/{src['slug']}/")
                    if det.get("userScore"):
                        if len(entry["s"]) >= 2:
                            entry["s"][1] = [det["userScore"], "Metacritic 用戶分"]
                        else:
                            entry["s"].append([det["userScore"], "Metacritic 用戶分"])
                except Exception:
                    pass
            return entry
        det = fetch_mc_detail(f"{MC}movie/{src['slug']}/")
        ek, tmdb_url = fetch_tmdb_id("movie", src["title"], src["releaseDate"][:4])
        s_arr = [new_s0]
        if det.get("userScore"):
            s_arr.append([det["userScore"], "Metacritic 用戶分"])
        else:
            s_arr.append(["—", "用戶分人數不足"])
        key = f"movie:{src['slug']}"
        gemini_queue.append({
            "key": key,
            "kind": "movie",
            "title": src["title"],
            "releaseDate": src["releaseDate"],
            "score": src["score"],
            "reviewCount": src["reviewCount"],
            "description": det.get("description", ""),
            "quotes": det.get("quotes", []),
        })
        return {
            "_key": key,
            "ek": ek,
            "t": src["title"],
            "s": s_arr,
            "img": det.get("ogImage", ""),
            "o": tmdb_url or f"{MC}movie/{src['slug']}/",
            "ol": "TMDB 頁面" if tmdb_url else "官網",
            "rv": f"{MC}movie/{src['slug']}/critic-reviews/",
            "u": f"{MC}movie/{src['slug']}/",
        }

    def build_tv_entry(src: dict) -> dict:
        old = old_tv.get(src["slug"]) or old_tv.get(src["title"].lower())
        new_s0 = [str(src["score"]), f"Metascore · {src['reviewCount']} 篇劇評"]
        if old and old.get("o") and old.get("n"):
            entry = dict(old)
            old_s0 = entry["s"][0] if entry.get("s") else ["", ""]
            entry["s"] = list(entry.get("s") or [new_s0])
            entry["s"][0] = new_s0
            if src["slug"] in plat_map:
                merged_p = list(dict.fromkeys(list(entry.get("p") or []) + plat_map[src["slug"]]))
                entry["p"] = merged_p
            if old_s0 != new_s0:
                try:
                    det = fetch_mc_detail(entry.get("rv") or f"{MC}tv/{src['slug']}/")
                    if det.get("userScore"):
                        if len(entry["s"]) >= 2:
                            entry["s"][1] = [det["userScore"], "Metacritic 用戶分"]
                        else:
                            entry["s"].append([det["userScore"], "Metacritic 用戶分"])
                except Exception:
                    pass
            return entry
        season = src.get("seasonNumber") or 1
        rv_url = (old.get("rv") if old else "") or f"{MC}tv/{src['slug']}/season-{season}/"
        det = fetch_mc_detail(rv_url)
        ek = (old.get("ek") if old else "")
        tmdb_url = ""
        if ek and ek.startswith("tmdb:tv:"):
            tmdb_url = f"https://www.themoviedb.org/tv/{ek.split(':')[-1]}"
        else:
            ek, tmdb_url = fetch_tmdb_id("tv", src["title"], src["releaseDate"][:4])
        s_arr = [new_s0]
        if det.get("userScore"):
            s_arr.append([det["userScore"], "Metacritic 用戶分"])
        else:
            s_arr.append(["—", "用戶分人數不足"])
        key = f"tv:{src['slug']}"
        clean_title = re.sub(r"\s*\(\d{4}\)$", "", src["title"]).strip()
        suggested_t = (old.get("t") if old else "") or f"{clean_title} · Season {season}"
        gemini_queue.append({
            "key": key,
            "kind": "tv",
            "title": suggested_t,
            "releaseDate": src["releaseDate"],
            "score": src["score"],
            "reviewCount": src["reviewCount"],
            "knownPlatforms": plat_map.get(src["slug"], old.get("p", []) if old else []),
            "description": det.get("description", ""),
            "quotes": det.get("quotes", []),
        })
        return {
            "_key": key,
            "ek": ek,
            "t": suggested_t,
            "s": s_arr,
            "img": det.get("ogImage", "") or (old.get("img", "") if old else ""),
            "o": tmdb_url or rv_url,
            "ol": "TMDB 頁面" if tmdb_url else "官網",
            "rv": rv_url,
            "u": rv_url,
            "p": plat_map.get(src["slug"], old.get("p", []) if old else []),
        }

    def build_musical_entry(src: dict) -> dict:
        old = old_mus.get(src["slug"]) or old_mus.get(src["title"].lower())
        new_s0 = [str(src["score"]), f"CriticScore · {src['reviewCount']} 篇劇評"]
        if old:
            entry = dict(old)
            entry["s"] = [new_s0]
            if src["status"] == "closed" and src["closingDate"] and "閉幕" not in entry.get("n", ""):
                cd = dt.date.fromisoformat(src["closingDate"])
                entry["n"] = f"已於 {fmt_full_zh(cd)}閉幕。"
                entry["ne"] = f"Closed on {fmt_full_en(cd)}."
            return entry
        ek = fetch_wikidata_musical_id(src["title"])
        poster = src["poster"]
        if poster.startswith("/"):
            poster = "https://broadwayscorecard.com" + poster
        key = f"musical:{src['slug']}"
        gemini_queue.append({
            "key": key,
            "kind": "musical",
            "title": src["title"],
            "region": "Broadway" if src["category"] == "broadway" else "West End",
            "venue": src["venue"],
            "isRevival": src["isRevival"],
            "openingDate": src["openingDate"],
            "closingDate": src["closingDate"],
            "status": src["status"],
            "score": src["score"],
            "reviewCount": src["reviewCount"],
        })
        return {
            "_key": key,
            "ek": ek,
            "t": src["title"],
            "s": [new_s0],
            "img": poster,
            "o": f"{BS}{src['slug']}",
            "ol": "官網",
            "rv": f"{BS}{src['slug']}",
            "u": f"{BS}{src['slug']}",
        }

    new_movies = [build_movie_entry(x) for x in m_top]
    new_tv = [build_tv_entry(x) for x in t_top]
    new_mus = [build_musical_entry(x) for x in mus_top]

    # Build D.tv.extra from platform lists (excluding titles already in main TV top 10)
    main_tv_slugs = {extract_mc_slug(x.get("rv") or "") for x in new_tv}
    main_tv_titles = {x["t"].lower() for x in new_tv}
    extra_by_slug = {}
    for code in ("netflix", "apple", "disney", "paramount"):
        for src in plat_raw.get(code, []):
            sl = src["slug"]
            if sl in main_tv_slugs:
                continue
            old = old_tv.get(sl) or old_tv.get(src["title"].lower())
            if old and old["t"].lower() in main_tv_titles:
                continue
            if sl in extra_by_slug:
                if code not in extra_by_slug[sl]["p"]:
                    extra_by_slug[sl]["p"].append(code)
                continue
            if old:
                entry = {
                    "ek": old.get("ek", ""),
                    "t": old["t"],
                    "z": old["z"],
                    "m": old["m"],
                    "me": old["me"],
                    "s": [[str(src["score"]), f"Metascore · {src['reviewCount']} 篇劇評"]],
                    "pz": old["pz"],
                    "pe": old["pe"],
                    "r": old["r"],
                    "re": old["re"],
                    "img": old.get("img", ""),
                    "rv": old.get("rv", f"{MC}tv/{sl}/"),
                    "p": [code],
                }
                extra_by_slug[sl] = entry
            else:
                # Brand-new extra TV item
                season = src.get("seasonNumber") or 1
                rv_url = f"{MC}tv/{sl}/season-{season}/"
                try:
                    det = fetch_mc_detail(rv_url)
                except Exception:
                    det = {}
                ek, _ = fetch_tmdb_id("tv", src["title"], src["releaseDate"][:4])
                clean_title = re.sub(r"\s*\(\d{4}\)$", "", src["title"]).strip()
                suggested_t = f"{clean_title} · Season {season}"
                key = f"extra:{sl}"
                gemini_queue.append({
                    "key": key,
                    "kind": "tv_extra",
                    "title": suggested_t,
                    "releaseDate": src["releaseDate"],
                    "score": src["score"],
                    "reviewCount": src["reviewCount"],
                    "knownPlatforms": [code],
                    "description": det.get("description", ""),
                    "quotes": det.get("quotes", []),
                })
                extra_by_slug[sl] = {
                    "_key": key,
                    "ek": ek,
                    "t": suggested_t,
                    "s": [[str(src["score"]), f"Metascore · {src['reviewCount']} 篇劇評"]],
                    "img": det.get("ogImage", ""),
                    "rv": rv_url,
                    "p": [code],
                }
    new_extra = list(extra_by_slug.values())

    print(
        f"[ScreenWeekly] Movies={len(new_movies)}, TV={len(new_tv)}, "
        f"Musicals={len(new_mus)}, TV.extra={len(new_extra)}, new_for_gemini={len(gemini_queue)}"
    )

    if args.dry_run:
        print("=== DRY RUN SUMMARY ===")
        print("Movies:", [f"{x['t']} ({x['s'][0][0]})" for x in new_movies])
        print("TV:", [f"{x['t']} ({x['s'][0][0]})" for x in new_tv])
        print("Musicals:", [f"{x['t']} ({x['s'][0][0]})" for x in new_mus])
        if gemini_queue:
            print("Would call Gemini for:", [x["key"] for x in gemini_queue])
        else:
            print("No new titles -> zero Gemini API calls needed.")
        return

    # Fill new items via Gemini if any
    if gemini_queue:
        generated = call_gemini_for_new_items(gemini_queue)
        for bucket in (new_movies, new_tv, new_mus, new_extra):
            for it in bucket:
                k = it.pop("_key", None)
                if k:
                    g = generated.get(k)
                    if not g:
                        raise RuntimeError(f"Gemini response missing key {k}")
                    for field in ("t", "z", "m", "me", "pz", "pe", "r", "re", "n", "ne"):
                        if field in g and g[field] is not None:
                            it[field] = str(g[field])
                    if "p" in g and isinstance(g["p"], list) and not it.get("p"):
                        it["p"] = [p for p in g["p"] if p in ("netflix", "apple", "disney", "paramount")]
                    it.setdefault("n", "")
                    it.setdefault("ne", "")

    # Render updated index.html sections
    orig_html = INDEX_PATH.read_text("utf-8")
    updated = orig_html

    # 1. Header week badge
    week_zh = f"{week_year} 年第 {week_num} 週"
    week_en_hdr = f"Week {week_num}, {week_year}"
    week_en_u = f"week {week_num}, {week_year}"
    new_week_span = (
        f'<span class="week" data-en="{week_en_hdr}&lt;span class=&quot;wsep&quot;&gt; · &lt;/span&gt;updated {fmt_date_en(today)}">'
        f'{week_zh}<span class="wsep"> · </span>{fmt_date_zh(today)}更新</span>'
    )
    updated, n1 = re.subn(r'<span class="week" data-en="[^"]*">[\s\S]*?</span>', new_week_span, updated, count=1)
    if n1 != 1:
        raise RuntimeError("Failed to replace header week span")

    # 2. Method section: film date range, film/TV excluded notes, reading date
    updated = re.sub(
        r"past 6 months \(\d{4}-\d{2}-\d{2} to \d{4}-\d{2}-\d{2}\)",
        f"past 6 months ({cutoff_6m.isoformat()} to {today.isoformat()})",
        updated,
        count=1,
    )
    updated = re.sub(
        r"過去 6 個月（\d{4}-\d{2}-\d{2} 至 \d{4}-\d{2}-\d{2}）",
        f"過去 6 個月（{cutoff_6m.isoformat()} 至 {today.isoformat()}）",
        updated,
        count=1,
    )
    m_ex_zh, m_ex_en = build_excluded_sentence(m_excl_rev, m_excl_tie, 15, "movies")
    t_ex_zh, t_ex_en = build_excluded_sentence(t_excl_rev, t_excl_tie, 8, "tv")
    updated = re.sub(
        r'<p data-en="(?:Left out this week|No titles were left out this week)[^"]*">本週[^<]*</p>',
        f'<p data-en="{html_lib.escape(m_ex_en, quote=True)}">{html_lib.escape(m_ex_zh)}</p>',
        updated,
        count=1,
    )
    # Replace second occurrence (TV excluded note)
    def replace_tv_excl(match):
        return match.group(1) + f'<p data-en="{html_lib.escape(t_ex_en, quote=True)}">{html_lib.escape(t_ex_zh)}</p>'

    updated = re.sub(
        r'(<h3 data-en="TV series">劇集</h3><p data-en="[^"]*">[^<]*</p>)'
        r'<p data-en="(?:Left out this week|No titles were left out this week)[^"]*">本週[^<]*</p>',
        replace_tv_excl,
        updated,
        count=1,
    )
    updated = re.sub(
        r"Scores were read directly from each source on [A-Z][a-z]+ \d+, \d{4}",
        f"Scores were read directly from each source on {fmt_full_en(today)}",
        updated,
        count=1,
    )
    updated = re.sub(
        r"分數於 \d{4} 年 \d+ 月 \d+ 日從各來源頁面讀取",
        f"分數於 {fmt_full_zh(today)}從各來源頁面讀取",
        updated,
        count=1,
    )

    # 3. Replace D, X, EN blocks
    d_block = (
        "const D={\n"
        f"movies:{{lead:{js_str(D_old['movies']['lead'])},items:[\n"
        + ",\n".join(format_d_item(x, "movies") for x in new_movies)
        + "\n]},\n"
        f"tv:{{lead:{js_str(D_old['tv']['lead'])},items:[\n"
        + ",\n".join(format_d_item(x, "tv") for x in new_tv)
        + "\n]},\n"
        f"musicals:{{lead:{js_str(D_old['musicals']['lead'])},items:[\n"
        + ",\n".join(format_d_item(x, "musicals") for x in new_mus)
        + "\n]}\n};"
    )
    x_block = (
        "const X={\n"
        "movies:[\n" + ",\n".join(format_x_item(x, "movies") for x in new_movies) + "\n],\n"
        "tv:[\n" + ",\n".join(format_x_item(x, "tv") for x in new_tv) + "\n],\n"
        "musicals:[\n" + ",\n".join(format_x_item(x, "musicals") for x in new_mus) + "\n]};"
    )
    en_block = (
        "const EN={\n"
        "movies:[\n" + ",\n".join(format_en_item(x) for x in new_movies) + "\n],\n"
        "tv:[\n" + ",\n".join(format_en_item(x) for x in new_tv) + "\n],\n"
        "musicals:[\n" + ",\n".join(format_en_item(x) for x in new_mus) + "\n]};"
    )

    updated, n_d = re.subn(r"const D=\{[\s\S]*?\n\};", lambda _: d_block, updated, count=1)
    updated, n_x = re.subn(r"const X=\{[\s\S]*?\n\]\};", lambda _: x_block, updated, count=1)
    updated, n_en = re.subn(r"const EN=\{[\s\S]*?\n\]\};", lambda _: en_block, updated, count=1)
    if (n_d, n_x, n_en) != (1, 1, 1):
        raise RuntimeError(f"Failed to replace D/X/EN blocks: {(n_d, n_x, n_en)}")

    # 4. Update U.zh.week, U.en.week, WEEK
    updated = re.sub(r"week:'\d{4} 年第 \d+ 週'", f"week:'{week_zh}'", updated, count=1)
    updated = re.sub(r"week:'week \d+, \d{4}'", f"week:'{week_en_u}'", updated, count=1)
    updated = re.sub(r"WEEK='\d{4} 年第 \d+ 週'", f"WEEK='{week_zh}'", updated, count=1)

    # 5. Update D.tv.extra and main TV platform array
    extra_comment = f"// 平台篩選用的劇集（美國地區可在該平台觀看、{today.year} 年首播，Metacritic {today.isoformat()} 讀取）"
    updated = re.sub(r"// 平台篩選用的劇集（[^）]*）", extra_comment, updated, count=1)
    extra_block = "D.tv.extra=[\n" + ",\n".join(format_extra_item(x) for x in new_extra) + "\n];"
    updated, n_ex = re.subn(r"D\.tv\.extra=\[[\s\S]*?\n\];", lambda _: extra_block, updated, count=1)
    if n_ex != 1:
        raise RuntimeError("Failed to replace D.tv.extra block")

    plat_line = (
        "["
        + ",".join("[" + ",".join(js_str(p) for p in (x.get("p") or [])) + "]" for x in new_tv)
        + "].forEach((p,i)=>D.tv.items[i].p=p);"
    )
    updated, n_pl = re.subn(
        r"\[(?:\[[^\]]*\],?)+\]\.forEach\(\(p,i\)=>D\.tv\.items\[i\]\.p=p\);",
        lambda _: plat_line,
        updated,
        count=1,
    )
    if n_pl != 1:
        raise RuntimeError("Failed to replace TV platform array")

    # Write & validate with tools/check.js; roll back on failure
    INDEX_PATH.write_text(updated, encoding="utf-8")
    chk = subprocess.run(["node", str(CHECK_JS)], capture_output=True, text=True)
    if chk.returncode != 0:
        INDEX_PATH.write_text(orig_html, encoding="utf-8")
        raise RuntimeError(f"check.js failed (rolled back): {chk.stdout} {chk.stderr}")
    print("[ScreenWeekly]", chk.stdout.strip())


if __name__ == "__main__":
    main()
