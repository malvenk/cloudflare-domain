#!/usr/bin/env python3
"""從 sources.txt 抓取上游域名 -> 清洗 -> 去重 -> 輸出到 output/"""
import csv, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("output"); OUT.mkdir(exist_ok=True)
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
TOKEN_RE = re.compile(r"[A-Za-z0-9._\-]+")

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cf-domain-collector/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="ignore")

def parse(text):
    found = set()
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        line = re.sub(r"^https?://", "", line, flags=re.I).split("/")[0]
        for tok in TOKEN_RE.findall(line):
            tok = tok.lower().strip(".")
            if IPV4_RE.match(tok):      # 排除純 IP
                continue
            if DOMAIN_RE.match(tok):
                found.add(tok)
    return found

def main():
    sources = [l.strip() for l in Path("sources.txt").read_text().splitlines()
               if l.strip() and not l.startswith("#")]
    domain_src, stats = {}, []
    # 手動維護的域名
    extra = Path("extra-domains.txt")
    if extra.exists():
        for d in parse(extra.read_text()):
            domain_src.setdefault(d, set()).add("manual:extra-domains.txt")
    for url in sources:
        try:
            ds = parse(fetch(url))
            for d in ds:
                domain_src.setdefault(d, set()).add(url)
            stats.append((url, len(ds), "ok"))
            print(f"[OK]   {url} -> {len(ds)}")
        except Exception as e:
            stats.append((url, 0, f"fail: {e}"))
            print(f"[FAIL] {url}: {e}", file=sys.stderr)

    # 全部來源都失敗時不覆蓋舊資料
    if not domain_src:
        sys.exit("No domains collected, abort.")

    domains = sorted(domain_src)
    (OUT / "unique-domains.txt").write_text("\n".join(domains) + "\n")
    with open(OUT / "domain-report.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["domain", "source_count", "sources"])
        for d in domains:
            w.writerow([d, len(domain_src[d]), "|".join(sorted(domain_src[d]))])
    with open(OUT / "source-stats.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["source", "count", "status"]); w.writerows(stats)
    # 多來源共同收錄的域名，可信度較高
    multi = [d for d in domains if len(domain_src[d]) >= 2]
    (OUT / "multi-source-domains.txt").write_text("\n".join(multi) + "\n")
    print(f"Total unique: {len(domains)}, multi-source: {len(multi)}, "
          f"at {datetime.now(timezone.utc).isoformat()}")

if __name__ == "__main__":
    main()
