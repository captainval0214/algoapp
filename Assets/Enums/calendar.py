
from __future__ import annotations

from enum import StrEnum


def _normalize_event_name(label: str) -> str:
    """Normalize an economic calendar event label."""
    if not isinstance(label, str):
        raise TypeError("Event label must be a string.")

    return " ".join(label.casefold().split())


class CalendarCategory(StrEnum):
    EMPLOYMENT = "employment"
    INFLATION = "inflation"
    MONETARY_POLICY = "monetary_policy"
    POLICY_COMMUNICATION = "policy_communication"
    ECONOMIC_GROWTH = "economic_growth"
    BUSINESS_ACTIVITY = "business_activity"
    CONSUMER = "consumer"
    HOUSING = "housing"
    TRADE = "trade"
    COMMODITIES = "commodities"
    FISCAL_AND_BONDS = "fiscal_and_bonds"
    OTHER = "other"


    @classmethod
    def from_label(cls, label: str) -> CalendarCategory:
        """Infer a broad category from an economic calendar event name."""
        name = _normalize_event_name(label)

        # Specific classifications must take precedence over broad matches.
        if any(word in name for word in (
            "speaks",
            "testifies",
            "testimony",
            "press conference",
        )):
            return cls.POLICY_COMMUNICATION

        if _contains_any(name, (
            "cpi",
            "ppi",
            "pce",
            "inflation",
            "price index",
            "prices",
            "rpi",
        )):
            return cls.INFLATION

        if _contains_any(name, (
            "employment",
            "unemployment",
            "payroll",
            "job",
            "jobs",
            "earnings",
            "wage",
            "claimant",
            "labor",
            "labour",
        )):
            return cls.EMPLOYMENT

        if _contains_any(name, (
            "monetary policy",
            "policy rate",
            "interest rate",
            "cash rate",
            "overnight rate",
            "bank rate",
            "federal funds rate",
            "fomc",
            "ecb",
            "boe",
            "boc",
            "boj",
            "rba",
            "rbnz",
            "snb",
        )):
            return cls.MONETARY_POLICY

        if _contains_any(name, (
            "gdp",
            "industrial production",
        )):
            return cls.ECONOMIC_GROWTH

        if _contains_any(name, (
            "pmi",
            "manufacturing",
            "services",
            "business climate",
            "business confidence",
            "business outlook",
            "ifo",
        )):
            return cls.BUSINESS_ACTIVITY

        if _contains_any(name, (
            "retail sales",
            "consumer",
            "personal spending",
            "uom",
        )):
            return cls.CONSUMER

        if _contains_any(name, (
            "housing",
            "home sales",
            "home price",
            "house price",
            "building permits",
            "building approvals",
            "housing starts",
            "hpi",
        )):
            return cls.HOUSING

        if _contains_any(name, (
            "trade balance",
            "current account",
            "exports",
            "imports",
        )):
            return cls.TRADE

        if _contains_any(name, (
            "crude oil",
            "oil inventories",
        )):
            return cls.COMMODITIES

        if _contains_any(name, (
            "bond auction",
            "budget",
            "borrowing",
            "asset purchase facility",
        )):
            return cls.FISCAL_AND_BONDS

        return cls.OTHER


class CalendarEvent(StrEnum):
    """Canonical types for common events; uncommon labels map to OTHER."""

    UNEMPLOYMENT_CLAIMS = "unemployment_claims"
    UNEMPLOYMENT_RATE = "unemployment_rate"
    EMPLOYMENT_CHANGE = "employment_change"
    NON_FARM_PAYROLLS = "non_farm_payrolls"
    ADP_EMPLOYMENT_CHANGE = "adp_employment_change"
    AVERAGE_HOURLY_EARNINGS = "average_hourly_earnings"
    JOB_OPENINGS = "job_openings"

    RETAIL_SALES = "retail_sales"
    CONSUMER_CONFIDENCE = "consumer_confidence"
    CONSUMER_SENTIMENT = "consumer_sentiment"

    CPI = "cpi"
    CORE_CPI = "core_cpi"
    PPI = "ppi"
    CORE_PCE = "core_pce"

    FLASH_MANUFACTURING_PMI = "flash_manufacturing_pmi"
    FLASH_SERVICES_PMI = "flash_services_pmi"
    ISM_MANUFACTURING_PMI = "ism_manufacturing_pmi"
    ISM_SERVICES_PMI = "ism_services_pmi"

    GDP = "gdp"
    MONETARY_POLICY_STATEMENT = "monetary_policy_statement"
    POLICY_RATE = "policy_rate"
    POLICY_MINUTES = "policy_minutes"
    POLICY_SPEECH = "policy_speech"
    POLICY_PRESS_CONFERENCE = "policy_press_conference"
    CRUDE_OIL_INVENTORIES = "crude_oil_inventories"

    OTHER = "other"

    @property
    def first_tiers(self)->tuple[CalendarEvent,...]:
        return FIRST_TIER

    @property
    def second_tiers(self)->tuple[CalendarEvent,...]:
        return SECOND_TIER

    @property
    def third_tiers(self)->tuple[CalendarEvent,...]:
        return THIRD_TIER

    @classmethod
    def tier(cls,tier:int)->list[CalendarEvent]:
        if tier==1:
            return FIRST_TIER
        elif tier==2:
            return SECOND_TIER
        elif tier==3:
            return THIRD_TIER
        else:
            return []
    @property
    def is_tier1(self)->bool:
        return self in FIRST_TIER

    @property
    def is_tier2(self)->bool:
        return self in SECOND_TIER
    @property
    def is_tier3(self)->bool:
        return self in THIRD_TIER



    @classmethod
    def from_label(cls, label: str) -> CalendarEvent:
        """Map a source event label to a common event type."""
        name = _normalize_event_name(label)

        # Exact aliases take precedence over generic classifications.
        event = _EVENT_ALIASES.get(name)
        if event is not None:
            return event

        if _contains_any(name, (
            "speaks",
            "testifies",
            "testimony",
        )):
            return cls.POLICY_SPEECH

        if "press conference" in name:
            return cls.POLICY_PRESS_CONFERENCE

        return cls.OTHER


def _contains_any(value: str, keywords: tuple[str, ...]) -> bool:
    """Return True when any keyword occurs in the value."""
    return any(keyword in value for keyword in keywords)


_EVENT_ALIASES: dict[str, CalendarEvent] = {
    # Employment
    "unemployment claims": CalendarEvent.UNEMPLOYMENT_CLAIMS,
    "unemployment rate": CalendarEvent.UNEMPLOYMENT_RATE,
    "employment change": CalendarEvent.EMPLOYMENT_CHANGE,
    "employment change q/q": CalendarEvent.EMPLOYMENT_CHANGE,
    "non-farm employment change": CalendarEvent.NON_FARM_PAYROLLS,
    "adp non-farm employment change": CalendarEvent.ADP_EMPLOYMENT_CHANGE,
    "average hourly earnings m/m": CalendarEvent.AVERAGE_HOURLY_EARNINGS,
    "average earnings index 3m/y": CalendarEvent.AVERAGE_HOURLY_EARNINGS,
    "jolts job openings": CalendarEvent.JOB_OPENINGS,

    # Consumer
    "retail sales m/m": CalendarEvent.RETAIL_SALES,
    "core retail sales m/m": CalendarEvent.RETAIL_SALES,
    "retail sales q/q": CalendarEvent.RETAIL_SALES,
    "core retail sales q/q": CalendarEvent.RETAIL_SALES,
    "cb consumer confidence": CalendarEvent.CONSUMER_CONFIDENCE,
    "prelim uom consumer sentiment": CalendarEvent.CONSUMER_SENTIMENT,
    "revised uom consumer sentiment": CalendarEvent.CONSUMER_SENTIMENT,

    # Inflation
    "cpi m/m": CalendarEvent.CPI,
    "cpi y/y": CalendarEvent.CPI,
    "cpi q/q": CalendarEvent.CPI,
    "cpi flash estimate y/y": CalendarEvent.CPI,
    "core cpi m/m": CalendarEvent.CORE_CPI,
    "core cpi y/y": CalendarEvent.CORE_CPI,
    "core cpi flash estimate y/y": CalendarEvent.CORE_CPI,
    "ppi m/m": CalendarEvent.PPI,
    "core ppi m/m": CalendarEvent.PPI,
    "core pce price index m/m": CalendarEvent.CORE_PCE,

    # Business activity
    "flash manufacturing pmi": CalendarEvent.FLASH_MANUFACTURING_PMI,
    "french flash manufacturing pmi": CalendarEvent.FLASH_MANUFACTURING_PMI,
    "german flash manufacturing pmi": CalendarEvent.FLASH_MANUFACTURING_PMI,
    "flash services pmi": CalendarEvent.FLASH_SERVICES_PMI,
    "french flash services pmi": CalendarEvent.FLASH_SERVICES_PMI,
    "german flash services pmi": CalendarEvent.FLASH_SERVICES_PMI,
    "ism manufacturing pmi": CalendarEvent.ISM_MANUFACTURING_PMI,
    "ism services pmi": CalendarEvent.ISM_SERVICES_PMI,

    # Economic growth
    "gdp m/m": CalendarEvent.GDP,
    "gdp q/q": CalendarEvent.GDP,
    "prelim gdp q/q": CalendarEvent.GDP,
    "final gdp q/q": CalendarEvent.GDP,
    "advance gdp q/q": CalendarEvent.GDP,

    # Monetary policy
    "monetary policy statement": CalendarEvent.MONETARY_POLICY_STATEMENT,
    "rba rate statement": CalendarEvent.MONETARY_POLICY_STATEMENT,
    "rbnz rate statement": CalendarEvent.MONETARY_POLICY_STATEMENT,
    "rnbz rate statement": CalendarEvent.MONETARY_POLICY_STATEMENT,
    "fomc statement": CalendarEvent.MONETARY_POLICY_STATEMENT,

    "federal funds rate": CalendarEvent.POLICY_RATE,
    "official bank rate": CalendarEvent.POLICY_RATE,
    "cash rate": CalendarEvent.POLICY_RATE,
    "overnight rate": CalendarEvent.POLICY_RATE,
    "main refinancing rate": CalendarEvent.POLICY_RATE,
    "official cash rate": CalendarEvent.POLICY_RATE,
    "boj policy rate": CalendarEvent.POLICY_RATE,
    "snb policy rate": CalendarEvent.POLICY_RATE,

    "monetary policy meeting minutes": CalendarEvent.POLICY_MINUTES,
    "fomc meeting minutes": CalendarEvent.POLICY_MINUTES,

    # Commodities
    "crude oil inventories": CalendarEvent.CRUDE_OIL_INVENTORIES,
}

# Highest priority
FIRST_TIER: tuple[CalendarEvent, ...] = (
    CalendarEvent.POLICY_RATE,
    CalendarEvent.NON_FARM_PAYROLLS,
    CalendarEvent.CPI,
    CalendarEvent.CORE_CPI,
    CalendarEvent.CORE_PCE,
)

# Second priority
SECOND_TIER: tuple[CalendarEvent, ...] = (
    CalendarEvent.MONETARY_POLICY_STATEMENT,
    CalendarEvent.POLICY_MINUTES,
    CalendarEvent.POLICY_PRESS_CONFERENCE,
    CalendarEvent.UNEMPLOYMENT_CLAIMS,
    CalendarEvent.UNEMPLOYMENT_RATE,
    CalendarEvent.EMPLOYMENT_CHANGE,
    CalendarEvent.ADP_EMPLOYMENT_CHANGE,
    CalendarEvent.AVERAGE_HOURLY_EARNINGS,
)

# Third priority
THIRD_TIER: tuple[CalendarEvent, ...] = (
    CalendarEvent.RETAIL_SALES,
    CalendarEvent.CONSUMER_CONFIDENCE,
    CalendarEvent.CONSUMER_SENTIMENT,
    CalendarEvent.GDP,
    CalendarEvent.JOB_OPENINGS,
    CalendarEvent.PPI,
    CalendarEvent.FLASH_MANUFACTURING_PMI,
    CalendarEvent.FLASH_SERVICES_PMI,
    CalendarEvent.ISM_MANUFACTURING_PMI,
    CalendarEvent.ISM_SERVICES_PMI,
    CalendarEvent.CRUDE_OIL_INVENTORIES,
)