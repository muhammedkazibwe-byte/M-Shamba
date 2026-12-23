#!/usr/bin/env python3
"""M-Shamba price helper.

Reads the newest "Market Outlook" report from Farmgain Africa, picks out the
prices it can recognise, shows you what would change, and (after you say yes)
rewrites ONLY the marked price block inside index.html.

NOTE: written for the August 2026 report layout. Newer reports word things differently, so it may
recognise only some prices. Always check its output against the report.

It never invents numbers: anything it cannot find keeps its old value and
its old month, so a stale row is visible in the app.

Usage (needs Python 3, nothing else to install):
  python update_prices.py                  # fetch newest report, ask before saving
  python update_prices.py --yes            # save without asking
  python update_prices.py --url <report>   # use a specific report page
  python update_prices.py --page test.html # read a saved page instead (testing)
"""
import argparse, html as H, json, re, shutil, sys, urllib.request
from pathlib import Path

FEED = "https://farmgainafrica.org/feed/"
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
RNG = r"UGX\s*([\d,]{3,}(?:\s*[–-]\s*[\d,]{3,})?)"
BLOCK = re.compile(r"(// PRICES:START[^\n]*\n)const PR=(\{.*?\});\n(// PRICES:END)", re.S)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (M-Shamba price helper)"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")

def newest_report_url():
    for it in re.findall(r"<item>.*?</item>", get(FEED), re.S):
        t, l = re.search(r"<title>(.*?)</title>", it, re.S), re.search(r"<link>(.*?)</link>", it, re.S)
        if t and l and re.search(r"market outlook", H.unescape(t.group(1)), re.I):
            return l.group(1).strip()
    sys.exit("Could not find a 'Market Outlook' post in the Farmgain feed. Try --url.")

def to_text(page):
    page = re.sub(r"<(script|style).*?</\1>", "", page, flags=re.S | re.I)
    page = re.sub(r"</(td|th)>", " | ", page, flags=re.I)
    page = re.sub(r"<(br|/p|/tr|/li|/h\d)[^>]*>", "\n", page, flags=re.I)
    t = H.unescape(re.sub(r"<[^>]+>", " ", page)).replace("*", "")
    return re.sub(r"[ \t\xa0]+", " ", t)

def norm(r): return re.sub(r"\s*[–-]\s*", "–", r.strip())
def num(r): return int(r.replace(",", ""))
def sentences(t): return re.split(r"(?<=[.!?])\s+", t.replace("\n", " "))
def head(s): return re.split(r",?\s+(?:while|whereas|but|compared|at the)\b", s)[0]
def last_price(s):
    m = re.findall(RNG, s)
    return norm(m[-1]) if m else None
def trend(s):
    if re.search(r"\b(rose|rise|rising|increase|increment|firmed|climbed)\b", s, re.I): return "up"
    if re.search(r"\b(fell|fall|declin\w*|drop\w*|decreas\w*|eas(?:e|ed|es|ing)|softe\w*)\b", s, re.I): return "dn"
    return ""

def parse(text):
    m = re.search(r"(" + "|".join(MONTHS) + r")\s*,?\s*(\d{4})", text)
    period = f"{m.group(1)[:3]} {m.group(2)}" if m else None
    found = {}
    S = sentences(text)
    for s in S:                                     # maize, Kampala
        if "Kampala" in s and re.search(r"\bmaize\b", s, re.I) and "UGX" in s:
            h = head(s); p = last_price(h)
            if p: found["maize_kla"] = {"p": p, "t": trend(h)}; break
    for s in S:                                     # beans by variety, Kampala
        if "Kampala" in s and "Yellow beans" in s and "UGX" in s:
            for rid, name in (("beans_y", "Yellow beans"), ("beans_s", "Short Nambale"), ("beans_l", "Long Nambale")):
                mm = re.search(name + r"(?:(?!UGX).){0,90}" + RNG, s)
                if mm: found[rid] = {"p": norm(mm.group(1)), "t": trend(s)}
            break
    for s in S:                                     # groundnuts (not every month)
        if re.search(r"groundnut", s, re.I) and "UGX" in s and not re.search(r"border|Busia", s):
            p = last_price(head(s))
            if p: found["gnuts"] = {"p": p, "t": trend(s)}; break
    for key, rid in (("DAP", "dap"), ("Urea", "urea"), ("NPK 17-17-17", "npk")):   # fertilizer table
        mm = re.search(r"\b" + re.escape(key) + r"\s*\|\s*UGX\s*([\d,]+)(?:\s*(–|-|→)\s*([\d,]+))?\s*\|\s*([^|\n]*)", text)
        if mm:
            a, sep, b, tr = mm.groups()
            if sep == "→": p, n = b, num(b)
            elif sep: p, n = f"{a}–{b}", (num(a) + num(b)) // 2
            else: p, n = a, num(a)
            t = "up" if re.search(r"▲|ncrease", tr) else "dn" if re.search(r"▼|ecrease", tr) else "flat"
            found[rid] = {"p": p, "n": n, "t": t}
    return period, found

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(Path(__file__).resolve().parent.parent / "index.html"))
    ap.add_argument("--url"); ap.add_argument("--page"); ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    app = Path(a.file).read_text(encoding="utf-8")
    m = BLOCK.search(app)
    if not m: sys.exit("Price block not found in " + a.file)
    PR = json.loads(m.group(2))
    url = a.url or ("(saved page)" if a.page else newest_report_url())
    page = Path(a.page).read_text(encoding="utf-8") if a.page else get(url)
    period, found = parse(to_text(page))
    if not period: sys.exit("Could not read the report month; nothing changed.")
    print(f"Report: {url}\nMonth:  {period}\n")
    changes = 0
    for r in PR["rows"]:
        f = found.get(r["id"])
        if not f: print(f"  keep    {r['id']:<14} {r['p']:<14} ({r['d']}) - not found in this report"); continue
        old = (r["p"], r["t"]); r["p"], r["d"] = f["p"], period
        if "n" in f: r["n"] = f["n"]
        r["t"] = f["t"]   # an old trend no longer applies to a new month
        print(f"  UPDATE  {r['id']:<14} {old[0]:<14} -> {r['p']:<14} trend {old[1] or '-'} -> {r['t'] or '-'}"); changes += 1
    if not changes: sys.exit("\nNothing recognised in this report; file left unchanged.")
    print("\nCheck these against the report before you publish. Trends are guessed from words like 'rose' or 'fell'.")
    if not a.yes and input("Save these changes? [y/N] ").strip().lower() != "y": sys.exit("Not saved.")
    PR["period"] = period
    if a.url or not a.page: PR["url"] = url
    block = m.group(1) + "const PR=" + '{"period":%s,"url":%s,"rows":[\n%s\n]};\n' % (
        json.dumps(PR["period"], ensure_ascii=False), json.dumps(PR["url"]), ",\n".join(json.dumps(r, ensure_ascii=False) for r in PR["rows"])) + m.group(3)
    shutil.copy(a.file, a.file + ".bak")
    Path(a.file).write_text(app[:m.start()] + block + app[m.end():], encoding="utf-8")
    print(f"Saved. Backup: {a.file}.bak. Upload the updated index.html to your host.")

if __name__ == "__main__": main()
