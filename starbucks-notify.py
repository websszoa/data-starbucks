"""
스타벅스 신규·폐점 매장 메일 알림 준비

starbucks-changes.py 가 만든 starbucks/changes/latest.json 을
직전 커밋(HEAD)의 같은 파일과 비교해, 새로 감지된 신규·폐점 매장이 있을 때만
GitHub Actions 출력(send, subject)과 메일 본문 파일(mail_body.txt)을 만든다.

stores.json 을 갱신하기 전까지는 같은 변동이 매일 반복해서 잡히므로,
이미 전날 알린 매장은 다시 알리지 않는다.
"""

import json
import os
import subprocess
from pathlib import Path

CHANGES_PATH = "starbucks/changes/latest.json"
BODY_PATH = Path("mail_body.txt")


def load_current():
    with open(CHANGES_PATH, encoding="utf-8") as file:
        return json.load(file)


def load_previous():
    """직전 커밋의 changes/latest.json. 없으면 빈 값."""
    try:
        raw = subprocess.run(
            ["git", "show", f"HEAD:{CHANGES_PATH}"],
            capture_output=True, text=True, check=True,
        ).stdout
        return json.loads(raw)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return {}


def ids(data, key):
    return {store["id"] for store in data.get(key, [])}


def format_store(store):
    line = f"- {store.get('name', '')}점 (id {store.get('id', '')})\n  {store.get('address', '')}"
    opened = (store.get("draft") or {}).get("opened")
    if opened:
        line += f"\n  오픈일: {opened}"
    return line


def set_output(name, value):
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as file:
            file.write(f"{name}={value}\n")
    else:
        print(f"{name}={value}")


def main():
    current = load_current()
    previous = load_previous()

    new_added = [s for s in current.get("added", []) if s["id"] not in ids(previous, "added")]
    new_removed = [s for s in current.get("removed", []) if s["id"] not in ids(previous, "removed")]

    if not new_added and not new_removed:
        print("새로 감지된 신규·폐점 매장이 없어 메일을 보내지 않습니다.")
        set_output("send", "false")
        return

    date = current.get("date", "")
    lines = [
        f"스타벅스 매장 변동 알림 ({date})",
        "",
        f"기준 매장 수(stores.json): {current.get('stores_count')}개",
        f"현재 수집 매장 수: {current.get('current_count')}개",
        "",
    ]
    if new_added:
        lines.append(f"[신규 매장 {len(new_added)}개]")
        lines += [format_store(s) for s in new_added]
        lines.append("※ stores.json 에 자동으로 추가됩니다. (상세 정보를 못 받은 매장은 제외)")
        lines.append("")
    if new_removed:
        lines.append(f"[사라진 매장 {len(new_removed)}개]")
        lines += [format_store(s) for s in new_removed]
        lines.append("")
    lines.append("※ 사라진 매장은 폐점 외에 리뉴얼·일시 휴점으로 목록에서 빠진 경우일 수도 있습니다.")

    BODY_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    parts = []
    if new_added:
        parts.append(f"신규 {len(new_added)}")
    if new_removed:
        parts.append(f"폐점 {len(new_removed)}")
    subject = f"[스타벅스] {date} 매장 변동 - {', '.join(parts)}"

    print(BODY_PATH.read_text(encoding="utf-8"))
    set_output("send", "true")
    set_output("subject", subject)


if __name__ == "__main__":
    main()
