from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.metadata_filters import CURRENCY


class Entry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    day: int = Field(ge=1)
    period: Literal["morning", "afternoon", "evening"]
    name: str = Field(min_length=1, max_length=140)


class TravelerProfile(BaseModel):
    """Anonymous trip preferences, never a person or account record."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    destination: Literal["Vancouver", "Miami"]
    start: date
    end: date
    adults: int = Field(default=1, ge=1)
    ages: tuple[int, ...] = ()
    budget: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    currency: Literal["CAD", "USD"]
    interests: tuple[str, ...] = ()
    preference: Literal["indoor", "outdoor", "either"] = "either"
    accessibility: tuple[str, ...] = ()
    original: tuple[Entry, ...] = ()

    @property
    def children(self):
        return len(self.ages)

    @property
    def dates(self):
        return [self.start+timedelta(days=i) for i in range((self.end-self.start).days+1)]

    @model_validator(mode="after")
    def validate_trip(self):
        if self.end < self.start or CURRENCY[self.destination] != self.currency:
            raise ValueError("Check trip dates and destination currency")
        if any(not 0 <= age <= 17 for age in self.ages):
            raise ValueError("Enter ages from 0 to 17")
        slots = {(e.day, e.period) for e in self.original}
        if len(slots) != len(self.original) or any(d > len(self.dates) for d, _ in slots):
            raise ValueError("Every activity needs a unique period within the trip")
        return self
