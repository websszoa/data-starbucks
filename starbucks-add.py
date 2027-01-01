"""starbucks-changes.py 가 찾은 신규 매장을 starbucks/stores.json 끝에 자동으로 추가한다.

실행: python starbucks-add.py  (매일 starbucks-changes.py 다음에 자동 실행)

- changes/latest.json 의 added 에 있는 draft 를 그대로 추가하고 date·total·closed·count 를 맞춘다.
- 이미 있는 매장은 글자 하나 바꾸지 않고 새 매장만 끝에 끼워 넣으므로 직접 입력한 내용과 줄 모양이 그대로 남는다.
- 폐점(removed)·재개장(reopened)은 일시 휴점일 수 있어 자동으로 반영하지 않는다.
- 상세 정보를 못 받은 매장(has_detail: false)은 내용이 비어 있어 추가하지 않고 added 에 남겨 둔다.
"""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import re
import unicodedata

DATA_DIR = Path(__file__).resolve().parent / "starbucks"
STORES_PATH = DATA_DIR / "stores.json"
CHANGES_PATH = DATA_DIR / "changes" / "latest.json"
# 하루 신규가 이보다 많으면 매장 id 가 바뀌는 등 수집 이상으로 보고 추가하지 않는다.
MAX_NEW = 30
# 편집기(Prettier)와 같은 기준: 한 줄이 80칸 안에 들어가는 배열은 한 줄로 쓴다.
LINE_WIDTH = 80


def text_width(text):
    """한글처럼 넓은 글자는 두 칸으로 센다."""
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)


def render_store(store):
    """매장 1개를 stores.json 과 같은 모양의 글자로 바꾼다."""
    text = json.dumps(store, ensure_ascii=False, indent=2)
    text = "\n".join("    " + line for line in text.splitlines())

    def one_line(match):
        line = f'{match[1]}[{", ".join(part.strip() for part in match[2].split(chr(10)) if part.strip())}]{match[3]}'
        line = line.replace(",, ", ", ")
        return line if text_width(line) <= LINE_WIDTH else match[0]

    return re.sub(r'^( *"\w+": )\[\n((?: *".*",?\n)+) *\](,?)$', one_line, text, flags=re.M)


def insert_stores(raw, drafts, summary):
    """원본 글자를 유지한 채 맨 위 숫자를 고치고 매장을 끝에 끼워 넣는다."""
    head, item_key, body = raw.partition('"item": [')
    for key, value in summary.items():
        head, count = re.subn(rf'("{key}": )("[^"]*"|\d+)', lambda m: m[1] + json.dumps(value), head)
        if count != 1:
            raise SystemExit(f"stores.json 맨 위에서 {key} 를 찾지 못해 추가하지 않습니다.")
    end = re.search(r"\}\s*\]\s*\}\s*$", body)
    if not end:
        raise SystemExit("stores.json 의 끝 모양이 예상과 달라 추가하지 않습니다.")
    position = end.start() + 1
    added = "".join(",\n" + render_store(draft) for draft in drafts)
    return head + item_key + body[:position] + added + body[position:]


def main():
    today = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")
    changes = json.loads(CHANGES_PATH.read_text(encoding="utf-8"))
    if changes.get("date") != today:
        raise SystemExit(f"오늘 비교한 결과가 아니어서 추가하지 않습니다: {changes.get('date')}")

    raw = STORES_PATH.read_text(encoding="utf-8")
    stores = json.loads(raw)
    items = stores["item"]
    known = {str(item["id"]) for item in items}
    new = [row for row in changes["added"] if str(row["id"]) not in known]
    ready = [row for row in new if row.get("has_detail")]
    for row in new:
        if not row.get("has_detail"):
            print(f"상세 정보가 없어 건너뜀: {row['name']} ({row['id']})", flush=True)

    if not ready:
        print("stores.json 에 추가할 신규 매장이 없습니다.", flush=True)
        return
    if len(ready) > MAX_NEW:
        raise SystemExit(f"신규 매장이 {len(ready)}개나 되어 추가하지 않았습니다. changes/latest.json 을 확인하세요.")

    # 오래된 신규 매장부터 넣어 가장 최근 매장이 맨 끝에 오게 한다.
    drafts = [row["draft"] for row in reversed(ready)]
    items.extend(drafts)
    for row in reversed(ready):
        print(f"추가: {row['name']} ({row['id']})", flush=True)

    closed = sum(1 for item in items if item.get("closed"))
    summary = {"date": today, "total": len(items), "closed": closed, "count": len(items) - closed}
    stores.update(summary)
    result = insert_stores(raw, drafts, summary)
    if json.loads(result) != stores:
        raise SystemExit("추가한 결과가 예상과 달라 저장하지 않습니다.")
    # 쓰는 도중 멈춰도 원본이 깨지지 않도록 다른 파일에 쓴 뒤 바꾼다.
    temp_path = STORES_PATH.with_suffix(".tmp")
    temp_path.write_text(result, encoding="utf-8")
    temp_path.replace(STORES_PATH)
    print(f"신규 {len(ready)}개 추가 → 전체 {len(items)}개 / 현재 영업 {len(items) - closed}개", flush=True)


if __name__ == "__main__":
    main()
