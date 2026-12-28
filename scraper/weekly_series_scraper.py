import json
import re
import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from crypto_utils import xor_encrypt, xor_decrypt

import requests
from bs4 import BeautifulSoup, Comment

ENCRYPTED_URL = "HAEGGxpJRwJFRh1FFggZAkscSEYfXxsfFBwKBR8JXw=="

ENCRYPTED_ATV_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVsTFRVFFRxK"
ENCRYPTED_NOW_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVscDhRFFRxK"
ENCRYPTED_KANAL_D_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVsZAA0KCRYDQl5V"
ENCRYPTED_SHOW_TV_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVsBCQwcEQQDQl5V"
ENCRYPTED_STAR_TV_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVsBFQIZEQQDQl5V"
ENCRYPTED_TRT1_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVsGExdaSwJDVQ=="
ENCRYPTED_TV8_LOGO = "HAEGGxpJRwJFRh1FFggZAkscSEYfW1sVEhcYW1wDTBoXQVsGF1tFFRxK"

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "data" / "weekly_calendar.json"

CHANNELS = [
    "atv",
    "NOW",
    "Kanal D",
    "Show TV",
    "Star TV",
    "TRT 1",
    "TV8"
]

CHANNEL_LOGOS = {
    "atv": ENCRYPTED_ATV_LOGO,
    "NOW": ENCRYPTED_NOW_LOGO,
    "Kanal D": ENCRYPTED_KANAL_D_LOGO,
    "Show TV": ENCRYPTED_SHOW_TV_LOGO,
    "Star TV": ENCRYPTED_STAR_TV_LOGO,
    "TRT 1": ENCRYPTED_TRT1_LOGO,
    "TV8": ENCRYPTED_TV8_LOGO,
}

TURKISH_TRANSLATION = str.maketrans({
    "ç": "C",
    "Ç": "C",
    "ğ": "G",
    "Ğ": "G",
    "ı": "I",
    "I": "I",
    "İ": "I",
    "i": "I",
    "ö": "O",
    "Ö": "O",
    "ş": "S",
    "Ş": "S",
    "ü": "U",
    "Ü": "U",
})

MONTHS = {
    "Ocak": 1,
    "Şubat": 2,
    "Mart": 3,
    "Nisan": 4,
    "Mayıs": 5,
    "Haziran": 6,
    "Temmuz": 7,
    "Ağustos": 8,
    "Eylül": 9,
    "Ekim": 10,
    "Kasım": 11,
    "Aralık": 12
}

WEEKDAYS = {
    "PAZARTESI": 0,
    "SALI": 1,
    "CARSAMBA": 2,
    "PERSEMBE": 3,
    "CUMA": 4,
    "CUMARTESI": 5,
    "PAZAR": 6,
}


def normalize_text(value):
    if value is None:
        return ""

    normalized = unicodedata.normalize("NFKC", value)
    return normalized.translate(TURKISH_TRANSLATION).upper()


def detect_status(text):
    normalized = normalize_text(text)

    if "FINAL" in normalized:
        return "Final"
    if "BU HAFTA YOK" in normalized:
        return "Bu hafta yok"
    if "YENI BOLUM" in normalized:
        return "Yeni Bölüm"
    if "OZETSIZ" in normalized:
        return "Özetsiz"
    if "YENI DIZI" in normalized:
        return "Yeni Dizi"
    if "BELIRSIZ" in normalized:
        return "Belirsiz"

    return None


def fetch_page():
    resolved_url = xor_decrypt(ENCRYPTED_URL)

    response = requests.get(
        resolved_url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/140.0.0.0 Safari/537.36"
            ),
            "Accept": (
                "text/html,application/xhtml+xml,"
                "application/xml;q=0.9,image/avif,"
                "image/webp,*/*;q=0.8"
            ),
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        },
        timeout=30
    )
    response.raise_for_status()

    return BeautifulSoup(response.text, "html.parser")


def parse_date(text, today=None):
    match = re.search(
        r"(\d{1,2})\s+(\w+)\s+(\w+)",
        text
    )

    if not match:
        return None

    day, month, weekday = match.groups()

    today = today or datetime.now(
        ZoneInfo("Europe/Istanbul")
    ).date()
    month_number = MONTHS[month]
    parsed_date = date(today.year, month_number, int(day))
    expected_weekday = WEEKDAYS.get(normalize_text(weekday))

    if (
        expected_weekday is not None
        and parsed_date.weekday() != expected_weekday
    ):
        matching_dates = []
        for year in (today.year - 1, today.year + 1):
            try:
                candidate = date(year, month_number, int(day))
            except ValueError:
                continue

            if (
                candidate.weekday() == expected_weekday
                and abs((candidate - today).days) <= 7
            ):
                matching_dates.append(candidate)

        if matching_dates:
            parsed_date = min(
                matching_dates,
                key=lambda candidate: abs((candidate - today).days)
            )

    return {"date": parsed_date.isoformat(), "day": weekday}


def extract_channel_cells(row):
    channel_cells = {}

    for comment in row.find_all(
        string=lambda value: isinstance(value, Comment)
    ):
        comment_text = normalize_text(str(comment).strip())
        channel = next(
            (
                candidate
                for candidate in CHANNELS
                if comment_text.startswith(normalize_text(candidate))
            ),
            None
        )

        if channel:
            channel_cells[channel] = comment.find_next("td")

    return channel_cells


def extract_series_blocks(cell):
    html = "".join(
        str(child)
        for child in cell.contents
        if getattr(child, "name", None) != "td"
    )
    blocks = [html]

    if "---" in html:
        blocks = re.split(r"<br\s*/?>\s*---\s*<br\s*/?>", html, flags=re.IGNORECASE)

    parsed_blocks = []
    for block in blocks:
        if not block.strip():
            continue

        block_soup = BeautifulSoup(block, "html.parser")
        if not block_soup.get_text(strip=True):
            continue

        if block_soup.find("a", href=True):
            parsed_blocks.append(block_soup)

    return parsed_blocks


def resolve_channel_logo(channel):
    encrypted = CHANNEL_LOGOS.get(channel)
    if not encrypted:
        return None
    return xor_decrypt(encrypted)


def parse_series(cell, channel, date_info):
    items = []

    for block in extract_series_blocks(cell):
        link = block.find("a", href=True)
        if not link:
            continue

        name = link.get_text(strip=True)
        if not name:
            continue

        text = block.get_text(" ", strip=True)

        time_match = re.search(
            r"\b(\d{2}:\d{2})\b",
            text
        )

        episode_match = re.search(
            r"(\d+\.?\s*Bölüm)",
            text,
            re.IGNORECASE
        )

        image = block.find("img")

        items.append({
            "name": name,
            "url": xor_encrypt(link.get("href")) if link.get("href") else None,
            "image": xor_encrypt(image.get("src")) if image and image.get("src") else None,
            "channel": channel,
            "channelLogo": xor_encrypt(resolve_channel_logo(channel)) if resolve_channel_logo(channel) else None,
            "day": date_info["day"],
            "date": date_info["date"],
            "time": time_match.group(1) if time_match else None,
            "episode": episode_match.group(1) if episode_match else None,
            "status": detect_status(text),
        })

    return items


def prepare_for_storage(data):
    prepared = {
        "seriesCount": data["seriesCount"],
        "series": []
    }

    for item in data["series"]:
        prepared_item = dict(item)
        prepared_item["url"] = item.get("url")
        prepared_item["image"] = item.get("image")
        prepared_item["channelLogo"] = item.get("channelLogo")
        prepared["series"].append(prepared_item)

    return prepared


def scrape():
    soup = fetch_page()

    table = soup.find("table")

    if not table:
        raise RuntimeError("Dizi tablosu bulunamadı!")

    rows = table.find_all("tr")

    series = []

    for row in rows:
        cells = row.find_all("td", recursive=False)

        if not cells:
            continue

        date_info = parse_date(
            cells[0].get_text(" ", strip=True)
        )

        if not date_info:
            continue

        channel_cells = extract_channel_cells(row)
        if not channel_cells and len(cells) == len(CHANNELS) + 1:
            channel_cells = dict(zip(CHANNELS, cells[1:]))

        for channel in CHANNELS:
            cell = channel_cells.get(channel)
            if cell is None:
                continue

            for item in parse_series(
                cell,
                channel,
                date_info
            ):
                series.append(item)

    if not series:
        raise RuntimeError(
            "Hiçbir dizi bulunamadı. JSON güncellenmedi!"
        )

    return {
        "seriesCount": len(series),
        "series": series
    }



def main():
    data = scrape()
    payload = prepare_for_storage(data)

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    print(f"Toplam {len(payload['series'])} yayın kaydı bulundu.")
    print(f"JSON kaydedildi: {OUTPUT}")


if __name__ == "__main__":
    main()
