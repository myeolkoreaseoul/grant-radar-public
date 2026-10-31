#!/usr/bin/env python3
"""Grant Radar 공개 API에서 진행 중 공고를 조건으로 찾아 짧게 출력한다."""
import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.parse
import urllib.request

BASE = "https://grant.sealcpa.com/api/grants"
KST = dt.timezone(dt.timedelta(hours=9))


def fetch(params):
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    req = urllib.request.Request(f"{BASE}?{query}", headers={"User-Agent": "grant-radar-skill/1.0"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return json.load(res)["grants"]


def plain(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def deadline(value):
    digits = re.sub(r"\D", "", value or "")
    return dt.date(int(digits[:4]), int(digits[4:6]), int(digits[6:8])) if len(digits) == 8 else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--type", dest="applicant_type", help="예비창업자, 중소기업, 소상공인 등")
    p.add_argument("--age", type=float, help="업력(년)")
    p.add_argument("--region", help="지역, 예: 서울")
    p.add_argument("--capability", default="", help="신청자가 할 수 있는 것")
    p.add_argument("--intent", default="", help="이번에 원하는 것")
    p.add_argument("--keyword", action="append", default=[], help="제목·기관·분야·요약 키워드 (여러 번 가능)")
    p.add_argument("--days", type=int, help="N일 안에 마감하는 공고만")
    p.add_argument("--include-open-ended", action="store_true", help="마감일 없는 상시 공고 포함")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()

    grants = fetch({
        "applicantType": a.applicant_type,
        "businessAgeYears": a.age,
        "region": a.region,
        "capability": a.capability,
        "intent": a.intent,
    })
    today = dt.datetime.now(KST).date()
    rows = []
    for g in grants:
        blob = " ".join([g.get("title", ""), g.get("agency", ""), g.get("category", ""), plain(g.get("summary", ""))])
        if a.keyword and not any(k.lower() in blob.lower() for k in a.keyword):
            continue
        end = deadline(g.get("applyEnd"))
        if end is None and (a.days is not None and not a.include_open_ended):
            continue
        if end is not None and a.days is not None and (end - today).days > a.days:
            continue
        rows.append((end or dt.date.max, g, end))
    rows.sort(key=lambda r: r[0])
    rows = rows[: a.limit]

    if a.json:
        out = [{
            "id": g["id"],
            "title": g["title"],
            "agency": g.get("agency", ""),
            "applyEnd": end.isoformat() if end else "",
            "verdict": g["eligibility"]["verdict"],
            "reasons": g["eligibility"].get("reasons", []),
            "detail": f"{BASE}/{urllib.parse.quote(g['id'], safe='')}",
        } for _, g, end in rows]
        json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
        print()
        return

    print(f"{len(rows)}건 (전체 진행 중 {len(grants)}건 중)")
    for _, g, end in rows:
        left = f"D-{(end - today).days}" if end else "상시"
        print(f"- [{left}] {g['title']} · {g.get('agency', '')} · {g['eligibility']['verdict']} · id={g['id']}")


if __name__ == "__main__":
    main()
