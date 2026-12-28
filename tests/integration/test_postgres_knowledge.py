from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from rows import make_row

from cll_bot.adapters.postgres.database import Database
from cll_bot.adapters.postgres.doctors import PostgresDoctors
from cll_bot.adapters.postgres.knowledge import EntitySpec, PostgresKnowledgeBase
from cll_bot.adapters.postgres.lab_tests import PostgresLabTests
from cll_bot.adapters.postgres.migrate import migrate
from cll_bot.core.models import ResolveStatus

TESTS = [
    make_row(PostgresLabTests, 1, name="Lipid Profile", rate="2700"),
    make_row(PostgresLabTests, 2, name="Lipid Profile Random", rate="2700"),
    make_row(
        PostgresLabTests, 3, name="Blood C/E (Complete, CBC)", rate="900", synonyms="Complete Blood Count"
    ),
    make_row(PostgresLabTests, 4, name="Serum 25-OH Vitamin D", rate="4200"),
]
DOCTORS = [
    make_row(
        PostgresDoctors, "1", doctor_name="Dr. Sara Nawaz", department="Gynaecology", fee="2,500", area="DHA"
    ),
    make_row(
        PostgresDoctors, "2", doctor_name="Dr. Ahmed Khan", department="Cardiology", fee="3,000", area="DHA"
    ),
    make_row(PostgresDoctors, "3", doctor_name="Dr. Hina Ali", department="Gynaecology", area="Johar Town"),
    make_row(
        PostgresDoctors,
        "4",
        doctor_name="Dr. Zara Malik",
        department="Gynaecology",
        area="DHA",
        status=" On Leave",
    ),
]


@pytest.fixture
async def knowledge(isolated_database: Database) -> AsyncIterator[PostgresKnowledgeBase]:
    await migrate(isolated_database)
    await PostgresLabTests(isolated_database).replace(TESTS)
    await PostgresDoctors(isolated_database).replace(DOCTORS)
    yield PostgresKnowledgeBase(isolated_database)


@pytest.mark.parametrize(
    ("entity", "spoken", "status", "names"),
    [
        ("test", "lipid profile", ResolveStatus.RESOLVED, ["Lipid Profile"]),
        ("test", "complete blood count", ResolveStatus.RESOLVED, ["Blood C/E (Complete, CBC)"]),
        ("test", "vitamin d", ResolveStatus.RESOLVED, ["Serum 25-OH Vitamin D"]),
        ("test", "lipid", ResolveStatus.AMBIGUOUS, ["Lipid Profile", "Lipid Profile Random"]),
        ("test", "xyzabc", ResolveStatus.NONE, []),
        ("doctor", "dr sara", ResolveStatus.RESOLVED, ["Dr. Sara Nawaz"]),
        ("doctor", "cardiology", ResolveStatus.RESOLVED, ["Dr. Ahmed Khan"]),
        ("specialty", "gynae", ResolveStatus.CONFIRM, ["Gynaecology"]),  # one item for two doctors
        ("doctor_branch", "johar town", ResolveStatus.RESOLVED, ["Johar Town"]),
    ],
)
async def test_resolve_matches_what_the_caller_said(knowledge, entity, spoken, status, names):
    result = await knowledge.resolve(entity, spoken)

    assert (result.status, [c.name for c in result.candidates]) == (status, names)


async def test_facts_return_stored_values_unchanged(knowledge: PostgresKnowledgeBase):
    [sara] = (await knowledge.resolve("doctor", "dr sara")).candidates
    [lipid] = (await knowledge.resolve("test", "lipid profile")).candidates

    assert await knowledge.facts("doctor", sara.id, ["fee", "area"]) == {"fee": "2,500", "area": "DHA"}
    assert await knowledge.facts("test", lipid.id, ["rate", "when"]) == {"rate": "2700", "when": ""}


async def test_find_gives_each_matching_item_once(knowledge: PostgresKnowledgeBase):
    branches = await knowledge.find("doctor_branch", {"department": "Gynaecology"})
    doctors = await knowledge.find("doctor", {"department": "Gynaecology", "area": "DHA"})

    assert [c.name for c in branches] == ["DHA", "Johar Town"]
    assert [c.name for c in doctors] == ["Dr. Sara Nawaz", "Dr. Zara Malik"]
    assert await knowledge.facts("doctor", doctors[0].id, ["fee"]) == {"fee": "2,500"}


async def test_find_leaves_out_rows_holding_an_unless_value(knowledge: PostgresKnowledgeBase):
    away = {"status": ["on leave"]}  # any case, outer spaces ignored

    doctors = await knowledge.find("doctor", {"department": "Gynaecology", "area": "DHA"}, unless=away)
    branches = await knowledge.find("doctor_branch", {"department": "Gynaecology"}, unless=away)
    nobody = await knowledge.find("doctor", {"doctor_name": "Dr. Zara Malik"}, unless=away)

    assert [c.name for c in doctors] == ["Dr. Sara Nawaz"]
    assert [c.name for c in branches] == ["DHA", "Johar Town"]
    assert nobody == []


@pytest.mark.parametrize("bad_id", ['["999"]', "not-json", '["1", "2"]', "[1]", "{}"])
async def test_unknown_or_malformed_id_has_no_facts(knowledge: PostgresKnowledgeBase, bad_id: str):
    assert await knowledge.facts("test", bad_id, ["rate"]) == {}


async def test_unknown_entity_or_field_is_refused(knowledge: PostgresKnowledgeBase):
    with pytest.raises(ValueError, match="unknown entity"):
        await knowledge.resolve("center", "gulberg")
    with pytest.raises(ValueError, match="unknown or no fields"):
        await knowledge.facts("test", '["1"]', ["password"])


async def test_duplicate_doctor_in_one_area_is_refused(isolated_database: Database):
    await migrate(isolated_database)
    with pytest.raises(Exception, match="doctors_area_doctor_name"):
        await PostgresDoctors(isolated_database).replace([DOCTORS[0], DOCTORS[0]])


def test_spec_with_unknown_column_is_refused():
    with pytest.raises(ValueError, match="no columns"):
        EntitySpec(PostgresDoctors, key=("id",), name="doctor_name", search=("doctor_name",))
