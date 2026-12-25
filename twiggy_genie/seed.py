"""Initialize schema and seed catalogue once, without modifying accounts or existing inventory."""

import json
import os
from pathlib import Path

from sqlalchemy import func, select

from twiggy_genie.database import Database
from twiggy_genie.models import Dish, Restaurant

DATA_DIR = Path(__file__).resolve().parents[1] / "data/twiggy_genie_v1"


def seed_catalogue(database: Database) -> dict[str, int]:
    restaurants = json.loads((DATA_DIR / "restaurants.json").read_text())
    dishes = json.loads((DATA_DIR / "dishes.json").read_text())
    if len({r["id"] for r in restaurants}) != 120 or len({d["id"] for d in dishes}) != 3000:
        raise ValueError("Dataset identifier/count mismatch")
    database.create_schema()
    with database.transaction() as session:
        existing_restaurants = set(session.scalars(select(Restaurant.id)))
        existing_dishes = set(session.scalars(select(Dish.id)))
        session.add_all(
            Restaurant(**row) for row in restaurants if row["id"] not in existing_restaurants
        )
        session.flush()
        for row in dishes:
            if row["id"] not in existing_dishes:
                values = dict(row)
                price = values.pop("price")
                if not isinstance(price, int) or price <= 0:
                    raise ValueError("Seed price must be positive integer rupees")
                session.add(Dish(**values, price_paise=price * 100))
        session.flush()
        return {
            "restaurants": session.scalar(select(func.count()).select_from(Restaurant)),
            "dishes": session.scalar(select(func.count()).select_from(Dish)),
        }


def main() -> None:
    raw_url = os.environ.get("DATABASE_URL")
    if not raw_url:
        raise SystemExit("Set DATABASE_URL privately before seeding; no database details printed")
    database = None
    try:
        database = Database(raw_url)
        counts = seed_catalogue(database)
        print(json.dumps(counts))
    except Exception:
        raise SystemExit("Database initialization failed; connection details withheld") from None
    finally:
        if database:
            database.dispose()


if __name__ == "__main__":
    main()
