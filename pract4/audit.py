"""ПР № 4 (Вариант Б): Энергоаудит с детектором выбросов k·σ, бинарным поиском и CLI-меню."""

from pathlib import Path
from typing import Any

from loader import FLOOR_ID, KNOWN_ROOMS, N, load_meters

Record = dict[str, Any]

POWER_MAX: float = 6.0 + 0.5 * (N % 8)
WATER_MAX: float = 40.0 + 5.0 * (N % 6)
TEMP_MIN: float = 18.0
TEMP_MAX: float = 25.0 + float(N % 4)
K_SIGMA: float = 2.5 + 0.5 * (N % 2)


def median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 == 1 else (ordered[mid - 1] + ordered[mid]) / 2


def insertion_sort_desc(pairs: list[tuple[str, int]]) -> list[tuple[str, int]]:
    res = list(pairs)
    for i in range(1, len(res)):
        cur, j = res[i], i - 1
        while j >= 0 and res[j][1] < cur[1]:
            res[j + 1] = res[j]
            j -= 1
        res[j + 1] = cur
    return res


def binary_search(sorted_rooms: list[str], target: str) -> int:
    left, right = 0, len(sorted_rooms) - 1
    while left <= right:
        mid = (left + right) // 2
        if sorted_rooms[mid] == target:
            return mid
        if sorted_rooms[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1


def find_sigma_outliers(records: list[Record], k: float) -> list[str]:
    by_room: dict[str, list[Record]] = {}
    for rec in records:
        by_room.setdefault(rec["room_id"], []).append(rec)
    alerts: list[str] = []
    for room in sorted(by_room):
        vals = [r["power_kwh"] for r in by_room[room]]
        avg = sum(vals) / len(vals)
        sigma = (sum((v - avg) ** 2 for v in vals) / len(vals)) ** 0.5
        if sigma == 0:
            continue
        for rec in by_room[room]:
            z = (rec["power_kwh"] - avg) / sigma
            if abs(z) > k:
                alerts.append(
                    f"{rec['timestamp']} ауд. {room}: {rec['power_kwh']:.2f} кВт*ч (z={z:.1f})"
                )
    return alerts


def find_violations(records: list[Record]) -> list[Record]:
    out: list[Record] = []
    for r in records:
        if r["power_kwh"] > POWER_MAX:
            out.append({**r, "type": "СВЕТ_ПЕРЕРАСХОД"})
        if r["water_l"] > WATER_MAX:
            out.append({**r, "type": "ВОДА_ПРОТЕЧКА"})
        if not (TEMP_MIN <= r["temp_c"] <= TEMP_MAX):
            out.append({**r, "type": "ТЕМП_НАРУШЕНИЕ"})
    return out


def build_report(records: list[Record], err_cnt: int, viols: list[Record]) -> str:
    by_room: dict[str, list[Record]] = {}
    for rec in records:
        by_room.setdefault(rec["room_id"], []).append(rec)
    counts: dict[str, int] = {}
    for v in viols:
        counts[v["room_id"]] = counts.get(v["room_id"], 0) + 1

    lines = [
        "=" * 70,
        f"АКТ ЭНЕРГОАУДИТА КОРПУСА № 12 · ЭТАЖ {FLOOR_ID} (Вариант Б, N={N})",
        "=" * 70,
        f"1. ЗАГРУЗКА CSV: принято {len(records)} | отсеяно в errors.log: {err_cnt}",
        "\n2. СВОДКА ПО АУДИТОРИЯМ:",
    ]
    for room in sorted(by_room):
        pwr = [r["power_kwh"] for r in by_room[room]]
        wtr = [r["water_l"] for r in by_room[room]]
        lines.append(
            f"  Ауд. {room}: свет ср. {sum(pwr)/len(pwr):.2f} / мед. {median(pwr):.2f} кВт*ч | "
            f"вода {sum(wtr):.0f} л"
        )
    lines.append(f"\n3. РЕЙТИНГ НАРУШЕНИЙ (сортировка вставками, всего {len(viols)} ч):")
    for idx, (room, cnt) in enumerate(insertion_sort_desc(list(counts.items())), start=1):
        types = sorted({v["type"] for v in viols if v["room_id"] == room})
        lines.append(f"  {idx}. Ауд. {room} — {cnt} ч ({', '.join(types)})")

    pwr_set = {v["room_id"] for v in viols if v["type"] == "СВЕТ_ПЕРЕРАСХОД"}
    tmp_set = {v["room_id"] for v in viols if v["type"] == "ТЕМП_НАРУШЕНИЕ"}
    lines += [
        "\n4. ВЫБОРКИ НА МНОЖЕСТВАХ (set):",
        f"  Свет И температура (P & T):   {sorted(pwr_set & tmp_set) or 'нет'}",
        f"  Без пороговых нарушений:      {sorted(KNOWN_ROOMS - set(counts)) or 'нет'}",
        f"\n5. ТИХИЕ СТАТИСТИЧЕСКИЕ ВСПЛЕСКИ (правило {K_SIGMA}·σ):",
    ]
    for alert in find_sigma_outliers(records, K_SIGMA):
        lines.append(f"  ! {alert}")
    lines.append("=" * 70)
    return "\n".join(lines)


if __name__ == "__main__":
    assert binary_search(["12-501", "12-503", "12-505"], "12-503") == 1
    assert binary_search(["12-501", "12-503"], "12-999") == -1

    records, errors = load_meters("meters.csv")
    violations = find_violations(records)
    sorted_rooms = sorted(KNOWN_ROOMS)

    while True:
        print(f"\n--- МЕНЮ ЭНЕРГОАУДИТА ({FLOOR_ID}) ---")
        print("1 - Итоги импорта CSV     3 - Всплески k·σ")
        print("2 - Поиск аудитории       4 - Сформировать акт report.txt   0 - Выход")
        match input("Ваш выбор: ").strip():
            case "1":
                print(f"Принято: {len(records)}, в карантине errors.log: {len(errors)}")
            case "2":
                code = input("Введите номер аудитории: ").strip()
                pos = binary_search(sorted_rooms, code)
                if pos >= 0:
                    cnt = sum(1 for v in violations if v["room_id"] == code)
                    print(f"  [Найдена за O(log n)] Ауд. {code}: нарушений за смену — {cnt}")
                else:
                    print("  Аудитория не числится на этаже!")
            case "3":
                for line in find_sigma_outliers(records, K_SIGMA):
                    print("  !", line)
            case "4":
                txt = build_report(records, len(errors), violations)
                Path("report.txt").write_text(txt, encoding="utf-8")
                print(txt)
                print("[OK] Акт сохранён в report.txt!")
            case "0":
                print("Работа завершена.")
                break
            case _:
                print("  ! Неизвестная команда, введите цифру от 0 до 4.")

