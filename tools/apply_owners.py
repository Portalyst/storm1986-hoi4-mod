#!/usr/bin/env python3
"""Создаёт history/states-оверрайды по docs/owners.csv и docs/state_overrides.csv.

1) owners.csv: старый тег-владелец -> новый владелец (все штаты тега).
2) state_overrides.csv: конкретный state_id -> владелец (разделы стран, Африка).
Оригинальные файлы игры не трогаются.
"""
import csv
import re
import sys
from pathlib import Path

MOD = Path(__file__).resolve().parents[1]
VANILLA = Path("/home/portalyst/.local/share/Steam/steamapps/common/Hearts of Iron IV")
OUT_DIR = MOD / "history" / "states"
ALLOWED = {"USA", "JAP", "SOV", "GER", "EUR"}


def read_pairs(path):
    pairs = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.lower().startswith(("tag,", "state_id,")):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2 and parts[1]:
            pairs[parts[0]] = parts[1]
    return pairs


def set_owner(text, new):
    # Карта рисуется по controller, поэтому меняем обе строки: иначе штаты
    # остаются визуально за старым владельцем (например, ITA в Албании).
    for key in ("owner", "controller"):
        text = re.sub(
            rf"(?m)^(\s*{key}\s*=\s*)([A-Z][A-Z0-9_]*)",
            lambda m: m.group(1) + new,
            text,
        )
    # Италия больше не существует как государство: снимаем её притязания
    # на переданные ЕС штаты (Албания, Эпир, Шкодер).
    if new == "EUR":
        text = re.sub(r"(?m)^\s*add_claim_by\s*=\s*ITA\s*\n", "", text)
    return text


def strip_demilitarized(text):
    # Убираем демилитаризованные зоны для сценария 1983 (и =yes, и =no).
    text = re.sub(r"(?m)^\s*set_demilitarized_zone\s*=\s*(yes|no)\s*\n?", "", text)
    # подчистим пустые dated-блоки, оставшиеся после удаления
    text = re.sub(r"(?m)^(\s*\d+\.\d+\.\d+\s*=\s*\{)\s*\n(\s*\}\s*\n)", "", text)
    return text


def main():
    owners = read_pairs(MOD / "docs" / "owners.csv")
    overrides = read_pairs(MOD / "docs" / "state_overrides.csv")

    bad = {k: v for k, v in {**owners, **overrides}.items() if v not in ALLOWED}
    if bad:
        sys.exit(f"Неизвестный владелец: {bad}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    written = 0
    for src in sorted((VANILLA / "history" / "states").glob("*.txt")):
        text = src.read_text(encoding="utf-8-sig", errors="ignore")
        sid_match = re.search(r"\bid\s*=\s*(\d+)", text)
        owner_match = re.search(r"^\s*owner\s*=\s*([A-Z][A-Z0-9_]*)", text, re.M)
        if not sid_match or not owner_match:
            continue
        sid = sid_match.group(1)
        old = owner_match.group(1)

        new = overrides.get(sid) or owners.get(old)
        changed_owner = bool(new and new != old)
        has_dmz = "set_demilitarized_zone" in text
        if not changed_owner and not has_dmz:
            continue

        out = text
        if changed_owner:
            out = set_owner(out, new)
        if has_dmz:
            out = strip_demilitarized(out)
        (OUT_DIR / src.name).write_text(out, encoding="utf-8")
        written += 1

    print(f"Создано/обновлено state-файлов: {written}")
    print(f"Правил по тегам: {len(owners)}, по state_id: {len(overrides)}")


if __name__ == "__main__":
    main()
