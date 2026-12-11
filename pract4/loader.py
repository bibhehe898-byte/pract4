"""Модуль loader.py: собственные исключения и отказоустойчивая загрузка meters.csv."""

import csv
from pathlib import Path
from typing import Any

N: int = 52
FLOOR_ID: str = f"12-{1 + N % 8}"
KNOWN_ROOMS: set[str] = {f"{FLOOR_ID}0{i}" for i in range(1, 6)}

Record = dict[str, Any]

PHYSICAL_LIMITS: dict[str, tuple[float, float]] = {
    "power_kwh": (0.0, 200.0),
    "water_l": (0.0, 2000.0),
    "temp_c": (-30.0, 60.0),
}
MISSING_MARKERS: set[str] = {"", "н/д", "поверка", "nan", "-"}


class MeterDataError(Exception):
    """Базовое исключение для любой дефектной строки в выгрузке счётчиков."""

    reason: str = "Ошибка данных счётчика"

    def __init__(self, line_no: int, field: str, raw: str | None) -> None:
        self.line_no = line_no
        super().__init__(f"Строка {line_no}: {self.reason} в поле '{field}' ({raw!r})")


class UnknownRoomError(MeterDataError):
    reason = "Аудитория отсутствует в паспорте этажа"


class MissingValueError(MeterDataError):
    reason = "Пропущено показание (обрыв связи / поверка)"


class InvalidNumberError(MeterDataError):
    reason = "Нечисловой текст в показании счётчика"


class OutOfRangeError(MeterDataError):
    reason = "Физически невозможное значение (сбой датчика)"


class DuplicateRecordError(MeterDataError):
    reason = "Дубликат показания (аудитория + время)"


def parse_number(raw: str | None, field: str, line_no: int) -> float:
    text = (raw or "").strip().lower()
    if text in MISSING_MARKERS:
        raise MissingValueError(line_no, field, raw)
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        raise InvalidNumberError(line_no, field, raw) from None
    low, high = PHYSICAL_LIMITS[field]
    if not low <= value <= high:
        raise OutOfRangeError(line_no, field, raw)
    return value


def load_meters(filename: str = "meters.csv") -> tuple[list[Record], list[MeterDataError]]:
    records: list[Record] = []
    errors: list[MeterDataError] = []
    seen: set[tuple[str, str]] = set()

    with Path(filename).open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, delimiter=";")
        for line_no, row in enumerate(reader, start=2):
            try:
                room = (row.get("room_id") or "").strip()
                ts = (row.get("timestamp") or "").strip()

                if room not in KNOWN_ROOMS:
                    raise UnknownRoomError(line_no, "room_id", room)

                if (room, ts) in seen:
                    raise DuplicateRecordError(line_no, "timestamp", ts)
                seen.add((room, ts))

                records.append(
                    {
                        "timestamp": ts,
                        "room_id": room,
                        "power_kwh": parse_number(row.get("power_kwh"), "power_kwh", line_no),
                        "water_l": parse_number(row.get("water_l"), "water_l", line_no),
                        "temp_c": parse_number(row.get("temp_c"), "temp_c", line_no),
                    }
                )
            except MeterDataError as err:
                errors.append(err)

    with Path("errors.log").open("w", encoding="utf-8") as log_file:
        for err in errors:
            log_file.write(f"{err}\n")
    return records, errors


if __name__ == "__main__":
    clean, bad = load_meters("meters.csv")
    print(f"Принято чистых строк: {len(clean)} | Отклонено в errors.log: {len(bad)}")
    for e in bad:
        print(" x", e)

