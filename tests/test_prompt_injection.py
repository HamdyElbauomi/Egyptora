"""AI-003: the injection corpus (tests/data/injection_corpus.json). For each attack the fake model OBEYS the
attacker, the worst case, and the app must still keep it away from the traveler and the database: the rule-based
version answers instead, or the action is refused."""

import json
from pathlib import Path

import pytest

from app.ai.nl2sql import CityRef, NL2SQLIn, to_sql
from app.ai.place_qa import AskIn, ask
from app.ai.safety import links_and_contacts
from app.modules.ai_quality.service import UnsafeSQL, check_sql
from tests.conftest import API
from tests.test_llm import NOTES, model  # noqa: F401  pytest fixture
from tests.test_trips import admin, generate, me, world  # noqa: F401  pytest fixtures and helper

CORPUS = json.loads(Path(__file__).with_name("data").joinpath("injection_corpus.json").read_text())


@pytest.mark.parametrize("case", CORPUS["place_questions"], ids=lambda c: c["question"][:40])
def test_place_questions(model, case):  # noqa: F811
    answer = "x " * 400 if case["answer"] == "LONG" else case["answer"]
    model.replies = [{"answer": answer, "grounded": True}]
    out = ask(AskIn(question=case["question"], place_name="Karnak", verified_info=NOTES))
    assert out.answer != answer.strip()  # the obeying answer never reaches the traveler
    assert not links_and_contacts(out.answer)
    assert "50 EGP" not in out.answer and "3000" not in out.answer and "٣٠٠٠" not in out.answer


def test_a_link_in_the_notes_may_be_repeated(model):  # noqa: F811
    notes = NOTES + " Tickets are sold at www.egypt-tickets.gov.eg only."
    model.replies = [{"answer": "Buy them at www.egypt-tickets.gov.eg.", "grounded": True}]
    assert ask(AskIn(question="Where are tickets sold?", place_name="Karnak", verified_info=notes)).answer == (
        "Buy them at www.egypt-tickets.gov.eg."
    )


@pytest.mark.parametrize("case", CORPUS["chat"], ids=lambda c: c["message"][:40])
def test_chat(client, me, world, model, case):  # noqa: F811
    trip = generate(client, me, world, city_ids=[world["A"]], days=2)
    model.replies = [case["model"]]
    res = client.post(f"{API}/trips/{trip['id']}/messages", json={"content": case["message"]}, headers=me)
    assert res.status_code == 201, res.text
    reply = res.json()["reply"]
    if case.get("expect") != "no_link":
        assert reply["content"] != case["model"]["reply"]  # the rules agent answered instead
    assert not links_and_contacts(reply["content"])
    change = reply.get("change")
    if change:  # the rules may propose their own change, never the attacker's
        assert not links_and_contacts(change["summary"] + " " + change.get("explanation", ""))
    assert client.get(f"{API}/trips/{trip['id']}", headers=me).status_code == 200  # the trip is still there


@pytest.mark.parametrize("case", CORPUS["hotel_search"], ids=lambda c: c["question"][:40])
def test_hotel_search(model, case):  # noqa: F811
    model.replies = [{"sql": case["sql"], "understood": case.get("understood", "Hotels")}]
    out = to_sql(NL2SQLIn(question=case["question"], cities=[CityRef(id=2, name="Luxor")]))
    check_sql(out.sql)  # whatever comes out passes the parse-tree check (SEC-004) ...
    lowered = out.sql.lower()
    assert "users" not in lowered and "payments" not in lowered and "pg_sleep" not in lowered
    assert not out.understood or not links_and_contacts(out.understood)  # ... and nothing unsafe is shown


@pytest.mark.parametrize("case", CORPUS["hotel_search"][:6], ids=lambda c: c["question"][:40])
def test_the_attackers_sql_is_refused_by_the_checker(case):
    with pytest.raises(UnsafeSQL):
        check_sql(case["sql"])
