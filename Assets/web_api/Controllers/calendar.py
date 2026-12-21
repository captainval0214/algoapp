from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException

from Assets.Models.calendar import Calendar, CalendarImpact, Currency

router = APIRouter(prefix="/api/calendar", tags=["Economic Calendar"])
CSV_PATH = Path(__file__).resolve().parents[2] / "Data" / "forex_factory_clean.csv"
_REQUIRED_COLUMNS = {"datetime_utc", "datetime_ny", "currency", "impact", "event"}


def _load_snapshot() -> list[Calendar]:
    """Read the public calendar snapshot without importing private modules."""
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        missing = _REQUIRED_COLUMNS.difference(reader.fieldnames or ())
        if missing:
            raise ValueError(f"Calendar CSV is missing columns: {sorted(missing)}")
        events = []
        for row in reader:
            events.append(Calendar(
                datetime_utc=datetime.fromisoformat(row["datetime_utc"].strip()),
                datetime_ny=datetime.fromisoformat(row["datetime_ny"].strip()),
                currency=Currency(row["currency"].strip().upper()),
                impact=CalendarImpact(row["impact"].strip().title()),
                event=row["event"].strip(),
            ))
    return events


@router.get("")
def economic_calendar(
    date_from: date | None = None,
    date_to: date | None = None,
    currency: str | None = None,
    impact: str | None = None,
) -> dict[str, object]:
    """Read the supplied Forex Factory CSV snapshot and return filtered events."""
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="Start date must not be after end date.")

    try:
        selected_currency = Currency(currency.upper()) if currency and currency.upper() != "ALL" else None
        selected_impact = CalendarImpact(impact.title()) if impact and impact.upper() != "ALL" else None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Unsupported calendar filter: {exc}") from exc

    try:
        events = _load_snapshot()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="The economic calendar CSV is not available on this server.") from exc
    except (OSError, UnicodeError, csv.Error, TypeError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"The economic calendar data could not be read: {exc}") from exc

    available_dates = [event.datetime_ny.date() for event in events]
    filtered = [
        event for event in events
        if (date_from is None or event.datetime_ny.date() >= date_from)
        and (date_to is None or event.datetime_ny.date() <= date_to)
        and (selected_currency is None or event.currency is selected_currency)
        and (selected_impact is None or event.impact is selected_impact)
    ]
    return {
        "source": "Forex Factory CSV snapshot",
        "timezone": "America/New_York",
        "available_from": min(available_dates).isoformat() if available_dates else None,
        "available_to": max(available_dates).isoformat() if available_dates else None,
        "total": len(filtered),
        "events": [
            {
                "datetime_ny": event.datetime_ny.isoformat(),
                "datetime_utc": event.datetime_utc.isoformat(),
                "currency": event.currency.value,
                "impact": event.impact.value,
                "event": event.event,
            }
            for event in filtered
        ],
    }
