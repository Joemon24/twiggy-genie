"""Validated account/profile inputs and public responses; secrets are never serialized."""

import json
import math
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

from twiggy_genie.seed import DATA_DIR

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
ALLERGENS = frozenset({"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"})
_restaurants = json.loads((DATA_DIR / "restaurants.json").read_text())
CITIES = {row["city"].casefold(): row["city"] for row in _restaurants}
CITY_COORDINATES = {
    city: (
        sum(row["lat"] for row in _restaurants if row["city"] == city) / 20,
        sum(row["lng"] for row in _restaurants if row["city"] == city) / 20,
    ) for city in CITIES.values()
}


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=7)
    city: str = Field(min_length=1, max_length=32)
    budget: Decimal = Field(default=Decimal(500), gt=0, le=100000, decimal_places=2)
    address: str | None = Field(default=None, min_length=3, max_length=500)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def canonical_city(cls, value: str) -> str:
        canonical = CITIES.get(value.strip().casefold())
        if canonical is None:
            raise ValueError("Choose a supported dataset city")
        return canonical

    @field_validator("allergens")
    @classmethod
    def canonical_allergens(cls, values: list[str]) -> list[str]:
        result = sorted(set(value.strip().casefold() for value in values))
        if not set(result) <= ALLERGENS:
            raise ValueError("Unsupported allergen; use the documented dataset vocabulary")
        return result

    @model_validator(mode="after")
    def complete_address(self) -> Self:
        supplied = [self.address is not None, self.lat is not None, self.lng is not None]
        if any(supplied) and not all(supplied):
            raise ValueError("Supply address, lat and lng together, or omit all for a demo address")
        if any(v is not None and not math.isfinite(v) for v in [self.lat, self.lng]):
            raise ValueError("Coordinates must be finite")
        return self

    def database_values(self) -> dict:
        synthetic = self.address is None
        lat, lng = CITY_COORDINATES[self.city] if synthetic else (self.lat, self.lng)
        return {
            "diet": self.diet, "allergens": self.allergens, "city": self.city,
            "budget_paise": int(self.budget * 100),
            "address": self.address or f"Demo address in {self.city} (synthetic)",
            "lat": lat, "lng": lng, "synthetic_address": synthetic,
        }


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def canonical_email(cls, value: str) -> str:
        return value.strip().casefold()


class SignupInput(LoginInput):
    profile: ProfileInput


class ProfileOutput(BaseModel):
    user_id: str
    diet: Diet
    allergens: list[str]
    city: str
    budget_paise: int
    address: str
    lat: float
    lng: float
    synthetic_address: bool
    version: int
