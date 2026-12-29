"""거래처 뉴스: 비공개 목록(data/clients.json)의 회사 소식을 골라 카카오톡으로만 보낸다.

이 저장소와 GitHub 실행 기록은 공개다. 거래처 이름·기사 내용을 신문(docs/)이나
실행 기록(print)에 남기지 않는다. 오류도 종류만 출력한다(메시지에 검색어가 들어갈 수 있음).
"""
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from collect import fetch_rss

DATA = Path(__file__).parent / "data"
CLIENTS_PATH = DATA / "clients.json"
SEEN_PATH = DATA / "clients_seen.json"
PROMPT_PATH = Path(__file__).parent / "prompts" / "clients.md"
KEEP_DAYS = 7
MAX_ITEMS = 6
PER_CLIENT = 6  # 거래처당 AI에 넘기는 후보 수
GROUP = 8  # 한 번에 묶어 검색할 이름 수 (구글뉴스 요청 수를 줄인다)

TOOL = {
    "name": "submit_clients",
    "description": "고른 거래처 뉴스를 제출한다.",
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


def collect(clients: list[dict], seen: list[dict]) -> list[dict]:
    """제목에 거래처 이름이 실제로 들어간 기사만 모은다."""
    # 긴 이름부터 맞춰 봐야 이름이 겹치는 계열사를 구분한다
    aliases = sorted(((_norm(a), c["name"]) for c in clients for a in c["aliases"]), key=lambda x: -len(x[0]))
    words = [a for c in clients for a in c["aliases"]]
    links, titles = {s["link"] for s in seen}, {_norm(s["orig_title"]) for s in seen}
    count: dict[str, int] = {}
    found = []
    for i in range(0, len(words), GROUP):
        query = "(" + " OR ".join(f'"{w}"' for w in words[i:i + GROUP]) + ")"
        try:
            articles = fetch_rss(query, limit=100)
        except Exception as e:
            print(f"[경고] 거래처 뉴스 수집 일부 실패: {type(e).__name__}", file=sys.stderr)
            continue
        for a in articles:
            t = _norm(a["title"])
            name = next((n for alias, n in aliases if alias in t), None)
            if not name or a["link"] in links or t in titles or count.get(name, 0) >= PER_CLIENT:
                continue
            links.add(a["link"])
            titles.add(t)
            count[name] = count.get(name, 0) + 1
            found.append({**a, "client": name})
    return found


def pick(found: list[dict], seen: list[dict]) -> list[dict]:
    from summarize import ask

    index = {f"K{i}": a for i, a in enumerate(found, 1)}
    parts = ["## 이미 보낸 기사"] + [f"- {s['orig_title']}" for s in seen] if seen else []
    parts += ["## 후보 기사"] + [f"[{k}] ({a['client']}) {a['title']} ({a['source']})" for k, a in index.items()]
    data = ask("\n".join(parts), PROMPT_PATH.read_text(encoding="utf-8"), TOOL)
    items = []
    for it in data.get("items", []):
        src = index.pop(it.get("id"), None)  # 없는 ID(환각)와 중복은 버린다
        if src:
            items.append({**src, "orig_title": src["title"], "title": it["title"], "summary": it["summary"]})
    return items[:MAX_ITEMS]


def to_message(it: dict, first: bool) -> str:
    head = "■ 거래처 뉴스\n" if first else ""
    text = f"{head}[{it['client']}] {it['title']}\n  - {it['summary']}\n({it['source']})"
    return text if len(text) <= 200 else text[:199] + "…"


def run(today: date, send: bool) -> None:
    """실패해도 본 브리핑에 영향을 주지 않는다."""
    if not CLIENTS_PATH.exists():
        return
    try:
        clients = json.loads(CLIENTS_PATH.read_text(encoding="utf-8"))["clients"]
        seen = _load_seen(today)
        found = collect(clients, seen)
        items = pick(found, seen) if found else []
        print(f"4) 거래처 뉴스: 후보 {len(found)}건 → {len(items)}건 (내용은 카카오톡으로만)")
        if os.getenv("GITHUB_ACTIONS") != "true":  # 공개 실행 기록에는 내용을 남기지 않는다
            for i, it in enumerate(items):
                print(to_message(it, i == 0) + "\n")
        if not send:
            return
        from send_kakao import send_text

        for i, it in enumerate(items):
            send_text(to_message(it, i == 0), url=it["link"])
            seen.append({"date": today.isoformat(), "link": it["link"], "orig_title": it["orig_title"]})
            SEEN_PATH.write_text(json.dumps(seen, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"[경고] 거래처 뉴스 실패: {type(e).__name__}", file=sys.stderr)
