from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, time, timedelta, timezone
import re
from typing import Any

import requests
from bs4 import BeautifulSoup
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()
ROOM_NAMES = ["GGPoker", "iPoker", "Pokerdom", "CoinPoker", "WPN"]
GG_SCHEDULE_URL = "https://br-1.ggpoker.com/tournaments/daily-guarantees/"
WPN_SCHEDULE_URL = "https://www.americascardroom.eu/tournaments/schedule/"
TIMEOUT_SECONDS = 20


class DirectScheduleRequest(BaseModel):
    rooms: list[str] = Field(default_factory=lambda: list(ROOM_NAMES))
    date_from: str = ""
    date_to: str = ""


def _parse_datetime(value: str, fallback: datetime) -> datetime:
    if not value:
        return fallback
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        for pattern in ("%d.%m.%Y", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(value, pattern).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                pass
        else:
            return fallback
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _headers() -> dict[str, str]:
    return {"User-Agent": "Mozilla/5.0 (compatible; TournamentScheduleBot/1.0)", "Accept-Language": "en-US,en;q=0.9"}


def _get_soup(url: str) -> BeautifulSoup:
    response = requests.get(url, headers=_headers(), timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    if "access restricted" in response.text.lower() or "geo-restricted" in response.url.lower():
        raise RuntimeError("The room's public schedule page is restricted from this server region.")
    return BeautifulSoup(response.text, "html.parser")


def _text_cells(row: Any) -> list[str]:
    return [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"], recursive=False)]


def _find_schedule_table(soup: BeautifulSoup, required: tuple[str, ...]):
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if not rows:
            continue
        header = " ".join(_text_cells(rows[0])).lower()
        if all(token in header for token in required):
            return rows
    raise RuntimeError("Could not identify the schedule table on the room's official page.")


def _index(headers: list[str], *terms: str) -> int | None:
    for idx, header in enumerate(headers):
        normalized = header.lower().replace(" ", "").replace("-", "")
        if any(term.lower().replace(" ", "").replace("-", "") in normalized for term in terms):
            return idx
    return None


def _value(cells: list[str], idx: int | None) -> str:
    return cells[idx] if idx is not None and idx < len(cells) else ""


def _money(value: str) -> tuple[str, str]:
    match = re.search(r"(?:[$€£]|\bUSD\b|\bEUR\b|\bRUB\b)?\s*([0-9][0-9,.]*)", value, re.I)
    amount = match.group(1) if match else value.strip()
    currency = "EUR" if "€" in value or "EUR" in value.upper() else "GBP" if "£" in value else "USD" if "$" in value or "USD" in value.upper() else ""
    return amount, currency


def _tournament(room: str, name: str, start_at: datetime, buyin: str, gtd: str, details: str = "") -> dict[str, str]:
    amount, currency = _money(buyin)
    gtd_amount = re.sub(r"^[^0-9]*", "", gtd.strip()) if re.search(r"[0-9]", gtd) else "не задано"
    return {
        "id": f"{room.lower()}_{start_at.isoformat()}_{name}".replace(" ", "_"),
        "source": room.lower(), "room": room, "name": name, "priority": "",
        "buyin": amount, "currency": currency, "time_start": start_at.isoformat(),
        "start_at": start_at.isoformat(), "timezone": "UTC", "roi_str": "",
        "gtd": gtd_amount, "afs": "", "duration": "", "ev_mtt": "",
        "day_week": start_at.strftime("%a"), "details": details,
    }


def _weekday_tokens(value: str) -> set[int]:
    names = {"mon": 0, "monday": 0, "seg": 0, "segunda": 0, "tue": 1, "tues": 1, "tuesday": 1, "ter": 1, "terça": 1, "wed": 2, "wednesday": 2, "qua": 2, "quarta": 2, "thu": 3, "thurs": 3, "thursday": 3, "qui": 3, "quinta": 3, "fri": 4, "friday": 4, "sex": 4, "sexta": 4, "sat": 5, "saturday": 5, "sáb": 5, "sab": 5, "sun": 6, "sunday": 6, "dom": 6, "domingo": 6}
    found = set()
    lowered = value.lower()
    for token, weekday in names.items():
        if re.search(rf"(?<![a-z]){re.escape(token)}(?![a-z])", lowered):
            found.add(weekday)
    return found


def _ggpoker_schedule(window_start: datetime, window_end: datetime) -> list[dict[str, str]]:
    soup = _get_soup(GG_SCHEDULE_URL)
    rows = _find_schedule_table(soup, ("event", "buy-in", "gtd"))
    headers = _text_cells(rows[0])
    day_idx = _index(headers, "day")
    time_idx = _index(headers, "utc", "time")
    event_idx = _index(headers, "event", "tournament")
    buyin_idx = _index(headers, "buy-in", "buyin")
    gtd_idx = _index(headers, "gtd", "guarantee")
    if time_idx is None or event_idx is None:
        raise RuntimeError("The GGPoker schedule table is missing its time or event column.")
    result = []
    for row in rows[1:]:
        cells = _text_cells(row)
        clock = _value(cells, time_idx)
        name = _value(cells, event_idx)
        if not clock or not name:
            continue
        try:
            event_time = datetime.strptime(clock, "%H:%M").time()
        except ValueError:
            continue
        day_label = _value(cells, day_idx) if day_idx is not None else ""
        days = _weekday_tokens(day_label) if day_idx is not None else set(range(7))
        if len(days) == 2 and any(separator in day_label for separator in ("-", "–", "—")):
            first, last = sorted(days)
            days = set(range(first, last + 1))
        if not days:
            days = set(range(7))
        current = window_start.date()
        while current <= window_end.date():
            if current.weekday() in days:
                scheduled_at = datetime.combine(current, event_time, tzinfo=timezone.utc)
                if window_start <= scheduled_at <= window_end:
                    result.append(_tournament("GGPoker", name, scheduled_at, _value(cells, buyin_idx), _value(cells, gtd_idx)))
            current += timedelta(days=1)
    return result


def _wpn_schedule(window_start: datetime, window_end: datetime) -> list[dict[str, str]]:
    soup = _get_soup(WPN_SCHEDULE_URL)
    rows = _find_schedule_table(soup, ("date", "tournament", "buy-in"))
    headers = _text_cells(rows[0])
    date_idx = _index(headers, "date")
    event_idx = _index(headers, "tournament")
    detail_idx = _index(headers, "details")
    buyin_idx = _index(headers, "buy-in", "buyin")
    result = []
    for row in rows[1:]:
        cells = _text_cells(row)
        raw_date = _value(cells, date_idx)
        name = _value(cells, event_idx)
        if not raw_date or not name:
            continue
        parsed = None
        for pattern in ("%b %d, %Y %I:%M %p", "%B %d, %Y %I:%M %p", "%b %d %Y %I:%M %p"):
            try:
                parsed = datetime.strptime(raw_date, pattern).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                pass
        if parsed is None or not window_start <= parsed <= window_end:
            continue
        result.append(_tournament("WPN", name, parsed, _value(cells, buyin_idx), "", _value(cells, detail_idx)))
    return result


ROOM_ALIASES = {
    "ggpoker": "GGPoker", "ggnetwork": "GGPoker", "246": "GGPoker",
    "ipoker": "iPoker", "247": "iPoker", "pokerdom": "Pokerdom", "264": "Pokerdom",
    "coinpoker": "CoinPoker", "265": "CoinPoker", "wpn": "WPN", "252": "WPN",
}


def _fetch_room(room: str, window_start: datetime, window_end: datetime) -> tuple[list[dict[str, str]], dict[str, Any]]:
    try:
        if room == "GGPoker":
            data = _ggpoker_schedule(window_start, window_end)
        elif room == "WPN":
            data = _wpn_schedule(window_start, window_end)
        else:
            if room == "iPoker":
                return [], {"room": room, "status": "needs_lobby_source", "message": "RedStar Poker lists its tournament schedule only in the client. A reliable local lobby data adapter is not connected yet."}
            return [], {"room": room, "status": "needs_lobby_source", "message": "A complete current schedule was not confirmed on a public official page; a room-lobby source is needed."}
        return data, {"room": room, "status": "partial", "count": len(data), "message": "This adapter reads the room's public schedule page; full live-lobby coverage is not yet confirmed."}
    except Exception as exc:
        return [], {"room": room, "status": "unavailable", "message": str(exc)}


@router.post("/api/direct-tournaments")
def fetch_direct_tournaments(request: DirectScheduleRequest):
    now = datetime.now(timezone.utc)
    window_start = _parse_datetime(request.date_from, now)
    window_end = _parse_datetime(request.date_to, window_start + timedelta(days=7))
    if window_end < window_start:
        window_start, window_end = window_end, window_start
    selected = list(dict.fromkeys(ROOM_ALIASES.get(room.strip().lower(), room.strip()) for room in request.rooms))
    supported_rooms = set(ROOM_NAMES)
    results: list[dict[str, str]] = []
    statuses: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(_fetch_room, room, window_start, window_end): room for room in selected if room in supported_rooms}
        for future in as_completed(futures):
            data, status = future.result()
            results.extend(data)
            statuses.append(status)
    for room in selected:
        if room not in supported_rooms:
            statuses.append({"room": room, "status": "unsupported", "message": "No direct room adapter is configured."})
    results.sort(key=lambda item: (item["time_start"], item["room"], item["name"]))
    return {"status": "success", "data": results, "sources": sorted(statuses, key=lambda item: item["room"])}