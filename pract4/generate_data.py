"""Генератор выгрузки счётчиков этажа УГНТУ для ПР № 4 (код стенда менять не нужно).

Запуск: python generate_data.py 52
Создаёт файл meters.csv с показаниями 5 аудиторий за 48 часов и ~5% дефектных строк.
"""
import csv
import random
import sys
from datetime import datetime, timedelta

START = datetime(2026, 12, 1, 0, 0, 0)


def main() -> None:
    if len(sys.argv) < 2 or not sys.argv[1].isdigit():
        print("Использование: python generate_data.py N  (например: python generate_data.py 52)")
        sys.exit(1)
    n = int(sys.argv[1])
    rnd = random.Random(n * 100 + 4)

    floor = f"12-{1 + n % 8}"
    power_max = 6.0 + 0.5 * (n % 8)
    water_max = 40.0 + 5.0 * (n % 6)
    temp_max = 25.0 + float(n % 4)
    rooms = [f"{floor}0{i}" for i in range(1, 6)]

    rows: list[list[str]] = []
    protected: set[int] = set()
    quiet_hour = rnd.randint(6, 42)

    for h in range(48):
        ts = (START + timedelta(hours=h)).strftime("%Y-%m-%d %H:%M")
        is_day = 8 <= (h % 24) <= 20
        for i, room in enumerate(rooms):
            if i == 4:
                pwr = rnd.uniform(1.1, 1.8) if is_day else rnd.uniform(0.2, 0.4)
            else:
                pwr = rnd.uniform(1.8, power_max - 2.0) if is_day else rnd.uniform(0.2, 0.5)
            wtr = rnd.uniform(5.0, water_max - 15.0) if is_day else rnd.uniform(0.0, 1.5)
            tmp = rnd.gauss(21.5, 0.7)

            if i == 0 and 25 <= h <= 28:
                pwr = power_max + rnd.uniform(1.5, 3.5)
                protected.add(len(rows))
            elif i == 1 and 14 <= h <= 16:
                wtr = water_max + rnd.uniform(15.0, 30.0)
                protected.add(len(rows))
            elif i == 2 and 30 <= h <= 32:
                tmp = rnd.uniform(14.0, 16.2)
                pwr = power_max + rnd.uniform(1.0, 2.5)
                protected.add(len(rows))
            elif i == 4 and h == quiet_hour:
                pwr = power_max - 0.2
                protected.add(len(rows))

            rows.append([ts, room, f"{pwr:.2f}", f"{wtr:.1f}", f"{tmp:.1f}"])

    defects = ["comma", "comma2", "empty", "na", "text", "text2", "neg", "overflow", "room", "dup"]
    pool = [idx for idx in range(len(rows)) if idx not in protected]
    chosen = rnd.sample(pool, len(defects))
    dups: list[int] = []
    for kind, idx in zip(defects, chosen):
        col = rnd.choice([2, 3, 4])
        if "comma" in kind:
            rows[idx][col] = rows[idx][col].replace(".", ",")
        elif kind == "empty":
            rows[idx][col] = ""
        elif kind == "na":
            rows[idx][col] = "поверка"
        elif kind == "text":
            rows[idx][col] = "ошибка"
        elif kind == "text2":
            rows[idx][col] = "#ЗНАЧ!"
        elif kind == "neg":
            rows[idx][2] = "-15.0"
        elif kind == "overflow":
            rows[idx][3] = "99999.0"
        elif kind == "room":
            rows[idx][1] = "12-999"
        elif kind == "dup":
            dups.append(idx)
    for idx in sorted(dups, reverse=True):
        rows.insert(idx + 1, list(rows[idx]))

    with open("meters.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["timestamp", "room_id", "power_kwh", "water_l", "temp_c"])
        writer.writerows(rows)

    print(f"[OK] Создан файл meters.csv для блока {floor} ({len(rows)} строк, 5 аудиторий)")
    print(f"Нормативы: Свет <= {power_max} кВт*ч | Вода <= {water_max} л/ч | Т [18.0; {temp_max}] °C")


if __name__ == "__main__":
    main()

