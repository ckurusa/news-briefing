"""기업 소식: 비공개 목록(data/companies.json)의 회사 기사를 골라 신문과 카카오톡에 싣는다.

이 저장소와 GitHub 실행 기록은 공개다. 목록 자체와 카카오톡 내용은 남기지 않는다.
오류도 종류만 출력한다(메시지에 검색어가 들어갈 수 있음).
"""
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from collect import fetch_rss

DATA = Path(__file__).parent / "data"
COMPANIES_PATH = DATA / "companies.json"
SEEN_PATH = DATA / "companies_seen.json"
PROMPT_PATH = Path(__file__).parent / "prompts" / "companies.md"
KEEP_DAYS = 7
MAX_ITEMS = 6
PAPER_ITEMS = 3  # 신문에 싣는 최대 건수
PER_COMPANY = 6  # 관심 기업당 AI에 넘기는 후보 수
GROUP = 8  # 한 번에 묶어 검색할 이름 수 (구글뉴스 요청 수를 줄인다)

TOOL = {
    "name": "submit_companies",
    "description": "고른 관심 기업 뉴스를 제출한다.",
    "input_schema": {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {k: {"type": "string"} for k in ("id", "title", "summary")},
                    "required": ["id", "title", "summary"],
                },
            }
        },
        "required": ["items"],
    },
}


def _norm(s: str) -> str:
    return "".join(s.split()).lower()


def _load_seen(today: date) -> list[dict]:
    if not SEEN_PATH.exists():
        return []
    cutoff = (today - timedelta(days=KEEP_DAYS)).isoformat()
    return [s for s in json.loads(SEEN_PATH.read_text(encoding="utf-8")) if s["date"] >= cutoff]


def collect(companies: list[dict], seen: list[dict]) -> list[dict]:
    """제목에 관심 기업 이름이 실제로 들어간 기사만 모은다."""
    # 긴 이름부터 맞춰 봐야 이름이 겹치는 계열사를 구분한다
    aliases = sorted(((_norm(a), c["name"]) for c in companies for a in c["aliases"]), key=lambda x: -len(x[0]))
    words = [a for c in companies for a in c["aliases"]]
    links, titles = {s["link"] for s in seen}, {_norm(s["orig_title"]) for s in seen}
    count: dict[str, int] = {}
    found = []
    for i in range(0, len(words), GROUP):
        query = "(" + " OR ".join(f'"{w}"' for w in words[i:i + GROUP]) + ")"
        try:
            articles = fetch_rss(query, limit=100)
        except Exception as e:
            print(f"[경고] 관심 기업 뉴스 수집 일부 실패: {type(e).__name__}", file=sys.stderr)
            continue
        for a in articles:
            t = _norm(a["title"])
            name = next((n for alias, n in aliases if alias in t), None)
            if not name or a["link"] in links or t in titles or count.get(name, 0) >= PER_COMPANY:
                continue
            links.add(a["link"])
            titles.add(t)
            count[name] = count.get(name, 0) + 1
            found.append({**a, "company": name})
    return found


def pick(found: list[dict], seen: list[dict]) -> list[dict]:
    from summarize import ask

    index = {f"K{i}": a for i, a in enumerate(found, 1)}
    parts = ["## 이미 보낸 기사"] + [f"- {s['orig_title']}" for s in seen] if seen else []
    parts += ["## 후보 기사"] + [f"[{k}] ({a['company']}) {a['title']} ({a['source']})" for k, a in index.items()]
    data = ask("\n".join(parts), PROMPT_PATH.read_text(encoding="utf-8"), TOOL)
    items = []
    for it in data.get("items", []):
        src = index.pop(it.get("id"), None)  # 없는 ID(환각)와 중복은 버린다
        if src:
            items.append({**src, "orig_title": src["title"], "title": it["title"], "summary": it["summary"]})
    return items[:MAX_ITEMS]


def to_message(it: dict, title: str) -> str:
    head = f"■ {title}\n" if title else ""
    text = f"{head}[{it['company']}] {it['title']}\n  - {it['summary']}\n({it['source']})"
    return text if len(text) <= 200 else text[:199] + "…"


def gather(today: date) -> list[dict]:
    """오늘 보낼 기업 소식. 실패해도 본 브리핑에 영향을 주지 않도록 빈 목록을 돌려준다."""
    if not COMPANIES_PATH.exists():
        return []
    try:
        companies = json.loads(COMPANIES_PATH.read_text(encoding="utf-8"))["companies"]
        seen = _load_seen(today)
        found = collect(companies, seen)
        items = pick(found, seen) if found else []
        print(f"   기업 소식: 후보 {len(found)}건 → {len(items)}건")
        return items
    except Exception as e:
        print(f"[경고] 기업 소식 수집 실패: {type(e).__name__}", file=sys.stderr)
        return []


def for_paper(items: list[dict], briefing: dict) -> list[dict]:
    """신문에 실을 기업 소식: 다른 칸에 이미 실린 기사는 뺀다."""
    used = [it for v in briefing.values() for it in v if "link" in it]
    links, titles = {it["link"] for it in used}, {_norm(it["orig_title"]) for it in used}
    return [it for it in items if it["link"] not in links and _norm(it["orig_title"]) not in titles][:PAPER_ITEMS]


def deliver(items: list[dict], today: date, send: bool) -> None:
    """카카오톡 전송. 실패해도 예외를 던지지 않는다."""
    if not items:
        return
    try:
        title = json.loads(COMPANIES_PATH.read_text(encoding="utf-8")).get("kakao_title", "기업 소식")
        if os.getenv("GITHUB_ACTIONS") != "true":  # 공개 실행 기록에는 내용을 남기지 않는다
            for i, it in enumerate(items):
                print(to_message(it, "" if i else title) + "\n")
        if not send:
            return
        from send_kakao import send_text

        seen = _load_seen(today)
        for i, it in enumerate(items):
            send_text(to_message(it, "" if i else title), url=it["link"])
            seen.append({"date": today.isoformat(), "link": it["link"], "orig_title": it["orig_title"]})
            SEEN_PATH.write_text(json.dumps(seen, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   기업 소식 {len(items)}건 전송")
    except Exception as e:
        print(f"[경고] 기업 소식 전송 실패: {type(e).__name__}", file=sys.stderr)
