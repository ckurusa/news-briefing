"""네이버 블로그에 올릴 파일을 만든다 (공개용 기준, 오늘의 소재 제외).

- 나믿따신문_날짜.png : 신문 이미지 (블로그 편집기의 '사진' 버튼으로 업로드)
- 블로그글_날짜.html  : 기사 제목·요약·"원문 보기" 링크 목록 (브라우저에서 열어 복사해 편집기에 붙여넣기)
네이버 블로그는 공식 글쓰기 API가 없는 것으로 보여 자동 게시는 하지 않는다.
"""
from datetime import date
from html import escape
from pathlib import Path

from render_paper import WEEKDAYS, capture_png, to_html
from sections import SECTIONS

PAGES_URL = "https://ckurusa.github.io/news-briefing/"


HEADER_HEIGHT = 192  # 제호 + 시세 띠까지의 높이(px)


make_png = capture_png  # 폭 794px(A4). height를 작게 주면 위쪽만 캡처


def to_blog_html(briefing: dict, market: list[str], today: date) -> str:
    # 날짜와 시세는 헤더 이미지에 이미 들어 있어 글에서는 뺀다 (중복 방지)
    out = []
    for sec in SECTIONS:
        items = briefing.get(sec.key, [])
        if not items:
            continue
        out.append(f"<p><b>■ {escape(sec.label)}</b></p>")
        for i, it in enumerate(items, 1):
            out.append(
                f'<p>{i}. {escape(it["title"])}'
                + (f"<br>{escape(it['summary'])}" if it["summary"] else "")
                + f'<br>{escape(it["source"])} · <a href="{escape(it["link"])}">원문 보기</a></p>'
            )
    out.append(f'<p>신문 전체 보기: <a href="{PAGES_URL}">{PAGES_URL}</a></p>')
    out.append("<p>※ 요약은 기사 제목을 바탕으로 AI가 작성했습니다. 자세한 내용은 원문을 확인하세요.</p>")
    body = "\n".join(p for p in out if p)
    return (
        '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
        f"<title>블로그용 나믿따 신문 {today:%Y-%m-%d}</title>"
        '<style>body{font-family:"Malgun Gothic",sans-serif;max-width:720px;margin:24px auto;'
        "font-size:15px;line-height:1.7}p{margin:0 0 14px}</style></head><body>\n"
        f"{body}\n</body></html>\n"
    )


def make_blog(briefing: dict, market: list[str], today: date, out_dir: Path) -> tuple[Path, Path | None]:
    """블로그글 HTML과 헤더 이미지(제호+시세 띠)를 만든다. 기사 내용은 글로만 넣어 중복을 피한다."""
    out_dir.mkdir(exist_ok=True)
    html_path = out_dir / f"블로그글_{today:%Y-%m-%d}.html"
    html_path.write_text(to_blog_html(briefing, market, today), encoding="utf-8")
    paper_html = out_dir / "_blog_paper.html"
    paper_html.write_text(to_html(briefing, market, today, include_ideas=False), encoding="utf-8")
    png_path = out_dir / f"나믿따신문_헤더_{today:%Y-%m-%d}.png"
    try:
        ok = make_png(paper_html, png_path, HEADER_HEIGHT)
    finally:
        paper_html.unlink(missing_ok=True)
    return html_path, (png_path if ok else None)
