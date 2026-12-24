"""직접 관리하는 starbucks/stores.json 이 깨지지 않았는지 검사한다.

매장 정보를 새 형식으로 하나씩 옮기는 동안 예전 형식과 새 형식이 섞여 있어도 되도록,
항목마다 두 형식을 모두 허용한다. 커밋 전에 실행하면 된다.

    python starbucks-check.py            # 기본: starbucks/stores.json
    python starbucks-check.py 경로.json

- 오류(exit 1) : 자동화 스크립트나 API 를 쓰는 쪽이 실패할 수 있는 문제
                 (JSON 문법, id 누락·중복, 항목 값의 자료형이 틀림)
- 경고         : 동작에는 문제 없지만 확인이 필요한 것 (total·closed·count 불일치, 모르는 항목 등)

폐점 매장은 지우지 않고 "closed": "YYYY-MM-DD"(폐점 확인일)를 붙여 둔다.
최상위 total = 전체 매장 수, closed = 폐점 매장 수, count = 현재 영업 매장 수(total - closed)
"""

import json
import re
import sys
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent / "starbucks" / "stores.json"

# 항목별 허용 자료형. 예전 형식과 새 형식(여의도한강공원 등)을 모두 허용한다.
TEXT = "text"            # 문자열 또는 null
NUMBER = "number"        # 숫자 또는 null
TEXT_LIST = "text_list"  # 문자열 배열 또는 null
FIELDS = {
    "id": TEXT, "name": TEXT, "address": TEXT, "directions": TEXT, "description": TEXT,
    "lat": NUMBER, "lng": NUMBER,
    "type": TEXT_LIST, "opened": TEXT, "renewed": TEXT, "scale": TEXT_LIST, "view": TEXT_LIST,
    "seats": (TEXT, NUMBER), "smoking": TEXT, "pet": TEXT,
    "study": (TEXT, TEXT_LIST), "phone": TEXT, "services": TEXT_LIST,
    "parking": ("object", TEXT_LIST),  # 예전: {available, fee, ...} / 새 형식: 문자열 배열
    "images": TEXT_LIST, "space": TEXT_LIST, "restroom": TEXT_LIST, "transport": TEXT_LIST,
    "closed": TEXT,  # 폐점 확인일 (영업 중이면 없음)
}
REQUIRED = ("id", "name", "address")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def matches(value, kind):
    if value is None:
        return True
    if kind == TEXT:
        return isinstance(value, str)
    if kind == NUMBER:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == TEXT_LIST:
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    if kind == "object":
        return isinstance(value, dict)
    return False


def describe(kind):
    names = {TEXT: "문자열", NUMBER: "숫자", TEXT_LIST: "문자열 배열", "object": "객체"}
    kinds = kind if isinstance(kind, tuple) else (kind,)
    return " 또는 ".join(names[k] for k in kinds) + " 또는 null"


def check(path):
    errors, warnings = [], []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"파일이 없습니다: {path}"], [], {}
    except json.JSONDecodeError as error:
        return [f"JSON 문법 오류: {error.lineno}번째 줄 {error.colno}번째 칸 - {error.msg}"], [], {}

    if not isinstance(data, dict) or not isinstance(data.get("item"), list):
        return ['최상위는 {"kind", "date", "total", "closed", "count", "item": [...]} 형태여야 합니다.'], [], {}

    items = data["item"]
    closed_count = sum(1 for item in items if isinstance(item, dict) and item.get("closed"))
    expected = {"total": len(items), "closed": closed_count, "count": len(items) - closed_count}
    names = {"total": "전체", "closed": "폐점", "count": "현재 영업"}
    for key, value in expected.items():
        if data.get(key) != value:
            warnings.append(f"{key} 가 {data.get(key)} 인데 실제 {names[key]} 매장은 {value}개입니다.")
    if not isinstance(data.get("date"), str) or not DATE.match(data["date"]):
        warnings.append(f"date 가 YYYY-MM-DD 형식이 아닙니다: {data.get('date')!r}")

    seen = {}
    new_format = 0
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"item[{index}]: 매장이 객체({{...}})가 아닙니다.")
            continue
        label = f"item[{index}] {item.get('name') or '(이름 없음)'}({item.get('id')})"

        for key in REQUIRED:
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f"{label}: {key} 가 비어 있거나 문자열이 아닙니다.")
        store_id = item.get("id")
        if isinstance(store_id, str):
            if store_id in seen:
                errors.append(f"{label}: id 가 item[{seen[store_id]}] 와 중복됩니다.")
            seen.setdefault(store_id, index)

        for key, value in item.items():
            kind = FIELDS.get(key)
            if kind is None:
                warnings.append(f"{label}: 모르는 항목 '{key}' (오타가 아니라면 starbucks-check.py 의 FIELDS 에 추가)")
                continue
            kinds = kind if isinstance(kind, tuple) else (kind,)
            if not any(matches(value, k) for k in kinds):
                errors.append(f"{label}: {key} 는 {describe(kind)} 이어야 합니다. 현재 값: {json.dumps(value, ensure_ascii=False)[:80]}")

        for key in ("opened", "closed"):
            value = item.get(key)
            if isinstance(value, str) and not DATE.match(value):
                warnings.append(f"{label}: {key} 가 YYYY-MM-DD 형식이 아닙니다: {value!r}")
        if isinstance(item.get("parking"), list) or "space" in item:
            new_format += 1

    stats = {"total": len(items), "closed": closed_count, "new_format": new_format}
    return errors, warnings, stats


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    errors, warnings, stats = check(path)
    for message in warnings:
        print(f"[경고] {message}")
    for message in errors:
        print(f"[오류] {message}")
    if stats:
        print(f"전체 {stats['total']}개 / 폐점 {stats['closed']}개 / 현재 {stats['total'] - stats['closed']}개 / 새 형식 {stats['new_format']}개 / 오류 {len(errors)} / 경고 {len(warnings)}")
    if errors:
        sys.exit(1)
    print("stores.json 검사 통과")


if __name__ == "__main__":
    main()
