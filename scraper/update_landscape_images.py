from io import BytesIO
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import requests
from PIL import Image


ROOT_DIR = Path(__file__).resolve().parent.parent
SERIES_FILE = ROOT_DIR / "data" / "tv_series.json"
LANDSCAPE_DIR = ROOT_DIR / "assets" / "series" / "landscape"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    )
}
REQUEST_TIMEOUT = 25
SIDE_CROP_RATIO = 0.2

IMAGE_FORMATS = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"RIFF", ".webp"),
)
YOUTUBE_IMAGE_HOSTS = {"i.ytimg.com", "yt3.googleusercontent.com"}


class ChannelBannerNotFound(ValueError):
    pass


def get_series_image_name(name):
    normalized = unicodedata.normalize("NFKD", name)
    normalized = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    )
    normalized = normalized.lower().replace("ı", "i")
    return re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")


def read_image_format(data):
    for signature, extension in IMAGE_FORMATS:
        if data.startswith(signature):
            if extension == ".webp" and data[8:12] != b"WEBP":
                break
            return extension

    raise ValueError("YouTube yanıtı geçerli bir görsel değil.")


def crop_landscape(data):
    read_image_format(data)

    with Image.open(BytesIO(data)) as image:
        width, height = image.size
        left = round(width * SIDE_CROP_RATIO)
        right = round(width * (1 - SIDE_CROP_RATIO))

        if right <= left:
            raise ValueError("Görsel kırpma için yeterli genişlikte değil.")

        cropped = image.crop((left, 0, right, height))
        output = BytesIO()
        save_options = {}

        if image.format == "JPEG":
            if cropped.mode not in ("RGB", "L"):
                cropped = cropped.convert("RGB")
            save_options = {"quality": 95, "optimize": True}
        elif image.format == "WEBP":
            save_options = {"quality": 95, "method": 6}
        elif image.format == "PNG":
            save_options = {"optimize": True}

        cropped.save(output, format=image.format, **save_options)

    return output.getvalue()


def get_channel_banner_url(session, series):
    response = session.get(
        f"https://www.youtube.com/channel/{series['channelId']}",
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    banner_match = re.search(
        r'"banner":\{"imageBannerViewModel"',
        response.text
    )

    if not banner_match:
        raise ChannelBannerNotFound("YouTube kanal kapağı bulunamadı.")

    sources_start = response.text.find(
        '"sources":[',
        banner_match.end()
    )
    sources_end = response.text.find("]", sources_start)

    if sources_start < 0 or sources_end < 0:
        raise ChannelBannerNotFound("YouTube kanal kapağı bulunamadı.")

    sources = response.text[sources_start:sources_end]
    variants = re.findall(
        r'"url":"(https://yt3\.googleusercontent\.com/[^"]+)"'
        r'\s*,\s*"width":(\d+)',
        sources
    )

    if not variants:
        raise ChannelBannerNotFound("YouTube kanal kapağı bulunamadı.")

    source_url, _ = max(variants, key=lambda variant: int(variant[1]))
    return source_url


def download_landscape(session, series):
    source_url = get_channel_banner_url(session, series)
    hostname = urlparse(source_url).hostname

    if hostname not in YOUTUBE_IMAGE_HOSTS:
        raise ValueError(f"YouTube kanal kapağı URL'si geçersiz: {source_url}")

    response = session.get(
        source_url,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()
    image_data = crop_landscape(response.content)
    extension = read_image_format(image_data)

    filename = f"{get_series_image_name(series['name'])}{extension}"
    destination = LANDSCAPE_DIR / filename
    temporary_path = destination.with_suffix(
        destination.suffix + ".tmp"
    )

    LANDSCAPE_DIR.mkdir(parents=True, exist_ok=True)
    temporary_path.write_bytes(image_data)
    temporary_path.replace(destination)

    return source_url, destination.relative_to(ROOT_DIR).as_posix()


def keep_existing_image_name(series):
    existing_path = (ROOT_DIR / series.get("landscapePath", "")).resolve()

    if existing_path.parent != LANDSCAPE_DIR.resolve():
        return

    image_name = get_series_image_name(series["name"])
    destination = LANDSCAPE_DIR / f"{image_name}{existing_path.suffix}"

    if existing_path == destination or not existing_path.is_file():
        return

    if destination.exists():
        existing_path.unlink()
    else:
        existing_path.replace(destination)

    series["landscapePath"] = destination.relative_to(
        ROOT_DIR
    ).as_posix()


def restore_uncropped_image(session, series):
    if not series.get("landscapeCropApplied"):
        return

    source_url = series.get("landscapeSource", "")
    if urlparse(source_url).hostname not in YOUTUBE_IMAGE_HOSTS:
        raise ValueError("Kırpılmamış YouTube görsel kaynağı bulunamadı.")

    response = session.get(
        source_url,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()
    read_image_format(response.content)

    destination = ROOT_DIR / series["landscapePath"]
    temporary_path = destination.with_suffix(
        destination.suffix + ".tmp"
    )
    temporary_path.write_bytes(response.content)
    temporary_path.replace(destination)
    series.pop("landscapeCropApplied", None)


def remove_previous_landscape(series, local_path):
    previous_path = (ROOT_DIR / series.get("landscapePath", "")).resolve()
    current_path = (ROOT_DIR / local_path).resolve()

    if (
        previous_path != current_path
        and previous_path.parent == LANDSCAPE_DIR.resolve()
        and previous_path.is_file()
    ):
        previous_path.unlink()


def main():
    with SERIES_FILE.open("r", encoding="utf-8") as file:
        series_list = json.load(file)

    if not series_list:
        raise ValueError("tv_series.json boş veya bulunamadı.")

    session = requests.Session()
    success_count = 0
    failed_count = 0
    missing_banner_count = 0

    for series in series_list:
        try:
            source_url, local_path = download_landscape(
                session, series
            )
            remove_previous_landscape(series, local_path)
            series["landscapeSource"] = source_url
            series["landscapePath"] = local_path
            series["landscapeCropApplied"] = True
            success_count += 1
            print(f"OK: {series['name']} -> {local_path}")
        except ChannelBannerNotFound as error:
            missing_banner_count += 1
            try:
                keep_existing_image_name(series)
                restore_uncropped_image(session, series)
            except (
                KeyError,
                OSError,
                requests.RequestException,
                ValueError,
            ) as restore_error:
                failed_count += 1
                print(
                    f"HATA: {series.get('name', 'Dizi')} "
                    f"- mevcut görsel korunamadı: {restore_error}"
                )
                continue
            print(f"KAPAK YOK: {series.get('name', 'Dizi')} - {error}")
        except (
            KeyError,
            OSError,
            requests.RequestException,
            ValueError,
        ) as error:
            failed_count += 1
            print(f"HATA: {series.get('name', 'Dizi')} - {error}")

    temporary_series_file = SERIES_FILE.with_suffix(".tmp")
    temporary_series_file.write_text(
        json.dumps(series_list, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )
    temporary_series_file.replace(SERIES_FILE)

    print(
        f"\nLandscape görselleri indirildi: "
        f"{success_count}/{len(series_list)}"
    )

    if failed_count:
        print(f"İndirilemeyen görsel: {failed_count}")

    if missing_banner_count:
        print(f"YouTube kanal kapağı bulunmayan dizi: {missing_banner_count}")


if __name__ == "__main__":
    main()
