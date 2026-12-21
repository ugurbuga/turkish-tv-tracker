"""Add previous-episode rating comparisons to daily and weekly reports."""

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Optional


ROOT_DIR = Path(__file__).resolve().parent.parent
RATINGS_DIR = ROOT_DIR / "data" / "ratings"
WEEKLY_DIR = ROOT_DIR / "data" / "rating_weekly"
AUDIENCES = ("TOTAL", "AB", "ABC1")
CHANGE_FIELDS = ("previous_date", "previous_rating", "rating_change")
DAILY_HISTORY_DAYS = 365
WEEKLY_HISTORY_DAYS = 52 * 7


def _program_key(program: dict, context: str) -> tuple[str, str]:
    name = program.get("name")
    channel = program.get("channel")
    if not isinstance(name, str) or not isinstance(channel, str):
        raise ValueError(f"{context}: program adı veya kanalı geçersiz.")
    return name, channel


def _rating(program: dict, context: str) -> float:
    value = program.get("rating")
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{context}: program reytingi geçersiz.")
    return value


def _set_comparison(
    program: dict, previous: Optional[tuple[date, float]]
) -> None:
    if previous is None:
        program.update({field: None for field in CHANGE_FIELDS})
        return

    previous_date, previous_rating = previous
    program.update({
        "previous_date": previous_date.isoformat(),
        "previous_rating": previous_rating,
        "rating_change": round(program["rating"] - previous_rating, 2),
    })


def annotate_daily_reports(reports: dict[date, dict]) -> None:
    """Compare each daily entry with the latest same-audience entry in 365 days."""
    history = {audience: {} for audience in AUDIENCES}

    for report_date in sorted(reports):
        report = reports[report_date]
        audiences = report.get("audiences")
        if not isinstance(audiences, dict):
            raise ValueError(f"{report_date}: audiences alanı nesne olmalı.")

        for audience in AUDIENCES:
            programs = audiences.get(audience)
            if programs is None:
                continue
            if not isinstance(programs, list):
                raise ValueError(f"{report_date}: {audience} listesi geçersiz.")

            for program in programs:
                if not isinstance(program, dict):
                    raise ValueError(f"{report_date}: {audience} programı geçersiz.")
                context = f"{report_date}: {audience}"
                key = _program_key(program, context)
                current_rating = _rating(program, context)
                program["rating"] = current_rating

                previous = history[audience].get(key)
                if (
                    previous is not None
                    and (report_date - previous[0]).days > DAILY_HISTORY_DAYS
                ):
                    previous = None
                _set_comparison(program, previous)

            for program in programs:
                key = _program_key(program, f"{report_date}: {audience}")
                history[audience][key] = (
                    report_date,
                    _rating(program, f"{report_date}: {audience}"),
                )


def annotate_weekly_reports(reports: dict[date, dict]) -> None:
    """Compare weekly entries with the latest same-audience entry in 52 weeks."""
    history = {audience: {} for audience in AUDIENCES}

    for week_end in sorted(reports):
        report = reports[week_end]
        audiences = report.get("audiences")
        if not isinstance(audiences, dict):
            raise ValueError(f"{week_end}: audiences alanı nesne olmalı.")
        cutoff = week_end - timedelta(days=WEEKLY_HISTORY_DAYS)

        for audience in AUDIENCES:
            programs = audiences.get(audience)
            if programs is None:
                continue
            if not isinstance(programs, list):
                raise ValueError(f"{week_end}: {audience} listesi geçersiz.")

            for program in programs:
                if not isinstance(program, dict):
                    raise ValueError(f"{week_end}: {audience} programı geçersiz.")
                context = f"{week_end}: {audience}"
                key = _program_key(program, context)
                current_rating = _rating(program, context)
                program["rating"] = current_rating
                try:
                    date.fromisoformat(program["date"])
                except (KeyError, TypeError, ValueError) as error:
                    raise ValueError(
                        f"{week_end}: {audience} program tarihi geçersiz."
                    ) from error

                previous_entries = [
                    entry for entry in history[audience].get(key, [])
                    if entry[0] >= cutoff
                ]
                previous = None
                if previous_entries:
                    _, previous_date, previous_rating = max(previous_entries)
                    previous = (previous_date, previous_rating)
                _set_comparison(program, previous)

            for program in programs:
                key = _program_key(program, f"{week_end}: {audience}")
                try:
                    program_date = date.fromisoformat(program["date"])
                except (KeyError, TypeError, ValueError) as error:
                    raise ValueError(
                        f"{week_end}: {audience} program tarihi geçersiz."
                    ) from error
                history[audience].setdefault(key, []).append((
                    week_end,
                    program_date,
                    _rating(program, f"{week_end}: {audience}"),
                ))


def _load_reports(directory: Path, date_field: str) -> dict[date, dict]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Reyting klasörü bulunamadı: {directory}")

    reports = {}
    for file_path in sorted(directory.glob("*.json")):
        report_date = date.fromisoformat(file_path.stem)
        with file_path.open(encoding="utf-8") as file:
            report = json.load(file)
        if not isinstance(report, dict) or report.get(date_field) != report_date.isoformat():
            raise ValueError(f"Reyting raporu veya tarihi geçersiz: {file_path}")
        reports[report_date] = report
    return reports


def _save_reports(directory: Path, reports: dict[date, dict]) -> int:
    updated = 0
    for report_date, report in reports.items():
        output_file = directory / f"{report_date.isoformat()}.json"
        content = json.dumps(report, ensure_ascii=False, indent=4)
        if output_file.read_text(encoding="utf-8") == content:
            continue

        temp_file = output_file.with_suffix(".tmp")
        temp_file.write_text(content, encoding="utf-8")
        os.replace(temp_file, output_file)
        updated += 1
    return updated


def main() -> None:
    daily_reports = _load_reports(RATINGS_DIR, "date")
    weekly_reports = _load_reports(WEEKLY_DIR, "weekEnd")
    annotate_daily_reports(daily_reports)
    annotate_weekly_reports(weekly_reports)
    daily_updated = _save_reports(RATINGS_DIR, daily_reports)
    weekly_updated = _save_reports(WEEKLY_DIR, weekly_reports)
    print(
        f"Reyting farkları: {daily_updated} günlük, "
        f"{weekly_updated} haftalık dosya güncellendi."
    )


if __name__ == "__main__":
    main()
