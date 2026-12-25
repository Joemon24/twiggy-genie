"""SQLite verifies mapping/seed logic here; live Postgres verification is a separate gate."""

import json

import pytest
from sqlalchemy.exc import IntegrityError

from twiggy_genie.database import Database
from twiggy_genie.models import AccessSession, Dish, Profile, Restaurant, User
from twiggy_genie.seed import DATA_DIR, seed_catalogue


@pytest.fixture
def database(tmp_path):
    db = Database(f"sqlite:///{tmp_path / 'test.db'}", testing=True)
    db.create_schema()
    yield db
    db.dispose()


def test_seed_twice_matches_every_source_row_and_preserves_accounts(database):
    with database.transaction() as session:
        session.add(User(id="existing", is_eval=True))
    assert seed_catalogue(database) == {"restaurants": 120, "dishes": 3000}
    assert seed_catalogue(database) == {"restaurants": 120, "dishes": 3000}
    with database.session() as session:
        assert session.get(User, "existing") is not None
        for source in json.loads((DATA_DIR / "restaurants.json").read_text()):
            row = session.get(Restaurant, source["id"])
            assert all(getattr(row, key) == value for key, value in source.items())
        for source in json.loads((DATA_DIR / "dishes.json").read_text()):
            row = session.get(Dish, source["id"])
            assert row.price_paise == source["price"] * 100
            assert all(getattr(row, k) == v for k, v in source.items() if k != "price")


def test_existing_inventory_is_not_overwritten_on_repeat_seed(database):
    seed_catalogue(database)
    with database.transaction() as session:
        session.get(Restaurant, "R001").is_open = False
    seed_catalogue(database)
    with database.session() as session:
        assert session.get(Restaurant, "R001").is_open is False


def test_database_foreign_keys_reject_orphan_session(database):
    with pytest.raises(IntegrityError), database.transaction() as session:
        session.add(AccessSession(token_sha256="a" * 64, user_id="absent", expires_at=1))


def test_profile_constraints_reject_unknown_diet(database):
    with database.transaction() as session:
        session.add(User(id="owner"))
    with pytest.raises(IntegrityError), database.transaction() as session:
        session.add(Profile(
            user_id="owner", diet="invented", allergens=[], city="Pune", budget_paise=50000,
            address="Demo", lat=18.5, lng=73.9,
        ))


def test_sqlite_is_not_accepted_as_production_storage(tmp_path):
    with pytest.raises(ValueError, match="details withheld"):
        Database(f"sqlite:///{tmp_path / 'not-production.db'}")
