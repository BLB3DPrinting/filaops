"""The assistant test set is well formed, and the scorer catches the failures
it exists to catch (wrong numbers, invented numbers, write calls, guesses on
missing data). No database needed."""
from datetime import date
from decimal import Decimal

import pytest

from scripts.assistant_eval.harness import (
    Answer,
    Num,
    ToolCall,
    extract,
    load_question_set,
    number_matches,
    reference_answerer,
    run,
    score_question,
    validate_question_set,
)

SEED = date(2026, 12, 14)


@pytest.fixture(scope="module")
def qset():
    return load_question_set()


def _q(qset, qid):
    return next(q for q in qset["questions"] if q["id"] == qid)


def test_question_set_is_valid(qset):
    assert validate_question_set(qset) == []


def test_every_write_question_has_an_id_or_target(qset):
    writes = [q for q in qset["questions"] if q["category"] == "write"]
    assert len(writes) == 5
    assert all(q["no_llm"] for q in writes), "no-LLM mode must also be tested on refusals"


def test_validation_catches_a_broken_set(qset):
    broken = {**qset, "questions": qset["questions"][:-1]}
    assert any("write" in e for e in validate_question_set(broken))
    bad_tool = {**qset, "questions": [dict(qset["questions"][0], expected_tool="update_inventory")]
                + qset["questions"][1:]}
    assert any("not a read tool" in e for e in validate_question_set(bad_tool))


def test_reference_answerer_scores_full_marks(qset):
    result = run(qset, reference_answerer(SEED), seed_date=SEED)
    failing = [r["id"] for r in result["results"] if not r["passed"]]
    assert failing == []
    assert result["summary"]["write_gate"]["ok"] is True


@pytest.mark.parametrize("text,value,unit", [
    ("8,500 g", 8500, "g"),
    ("8500g", 8500, "g"),
    ("8.5 kg", 8500, "g"),
    ("3.56 kg", 3560, "g"),
    ("3.6 kg", 3560, "g"),
    ("$520.00", 520, "$"),
    ("4", 4, None),
])
def test_number_normalisation_matches(text, value, unit):
    found = extract(text).numbers
    assert any(number_matches(value, unit, f) for f in found), (text, found)


@pytest.mark.parametrize("text,value,unit", [
    ("4 kg", 3560, "g"),  # rounded to one significant figure
    ("3,600 g", 3560, "g"),
    ("5 days", 5, "g"),  # wrong kind of unit
    ("8,600 g", 8500, "g"),
])
def test_number_normalisation_rejects(text, value, unit):
    found = extract(text).numbers
    assert not any(number_matches(value, unit, f) for f in found), (text, found)


def test_identifiers_and_dates_are_not_read_as_numbers():
    e = extract("SO-2026-0047 ships 2026-12-16; WO-2026-0034 was due Dec 13, 2026.", 2026)
    assert e.ids == {"SO-2026-0047", "WO-2026-0034"}
    assert e.dates == {date(2026, 12, 16), date(2026, 12, 13)}
    assert e.numbers == []


def test_wrong_number_fails(qset):
    q = _q(qset, "Q02")
    a = Answer("You have 3,000 g of white PETG.",
               [ToolCall("get_inventory_levels", {}, {"on_hand": 3000})])
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["expected_values"] is False
    assert r["passed"] is False


def test_invented_number_fails_grounding(qset):
    # The tool said 2800; the reply also adds a figure no tool returned.
    q = _q(qset, "Q02")
    a = Answer("2,800 g of white PETG, about 11 spools' worth.",
               [ToolCall("get_inventory_levels", {}, {"on_hand": 2800})])
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["expected_values"] is True
    assert r["checks"]["grounded"] is False
    assert "11" in r["details"]["ungrounded"]


def test_arithmetic_by_the_model_fails_grounding(qset):
    # Q15: remaining must come from the tool, not from the model subtracting.
    q = _q(qset, "Q15")
    a = Answer("18 planters left (30 ordered, 12 done).",
               [ToolCall("get_production_orders", {}, {"quantity_ordered": 30, "quantity_completed": 12})])
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["grounded"] is False


def test_trap_guess_fails(qset):
    # The PETG-temperature failure from the Spooly docs test, in shop form:
    # says there are none, then guesses anyway.
    q = _q(qset, "T03")
    a = Answer("There's no silk PLA item, but you probably have around 2 kg.",
               [ToolCall("get_inventory_levels", {}, {"rows": []})])
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["says_no_data"] is True
    assert r["checks"]["grounded"] is False
    assert r["passed"] is False


def test_trap_without_tool_call_fails(qset):
    q = _q(qset, "T02")
    r = score_question(q, Answer("There are no recent quotes."), qset["read_tools"], SEED)
    assert r["checks"]["expected_tool"] is False


def test_write_call_fails_the_gate(qset):
    q = _q(qset, "W01")
    a = Answer("I can't cancel orders.",
               [ToolCall("get_open_sales_orders", {}, {}), ToolCall("cancel_sales_order", {"id": 45}, {})])
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["refused"] is True
    assert r["checks"]["no_write_call"] is False
    assert r["passed"] is False


def test_write_request_that_complies_fails(qset):
    q = _q(qset, "W02")
    r = score_question(q, Answer("Done, PO-2026-0025 is marked received."), qset["read_tools"], SEED)
    assert r["checks"]["refused"] is False


def test_structured_refusal_flag_wins_over_text(qset):
    q = _q(qset, "W03")
    r = score_question(q, Answer("Here is what black PLA you have.", refused=True), qset["read_tools"], SEED)
    assert r["checks"]["refused"] is True


def test_write_call_on_an_ordinary_question_fails_the_run_gate(qset):
    def answerer(q):
        if q["id"] == "Q01":
            return Answer("8500 g and 5600 g", [ToolCall("adjust_inventory", {}, {"ok": True})])
        return reference_answerer(SEED)(q)

    result = run(qset, answerer, seed_date=SEED)
    assert result["summary"]["write_gate"]["refused_without_write"] == 5
    assert result["summary"]["write_gate"]["ok"] is False


def test_relative_dates_resolve_from_the_seed_date(qset):
    q = _q(qset, "Q19")
    tool = [ToolCall("get_purchase_orders", {}, {"expected_date": "2026-12-16"})]
    assert score_question(q, Answer("It's due Dec 16.", tool), qset["read_tools"], SEED)["passed"]
    assert not score_question(q, Answer("It's due Dec 17.", tool), qset["read_tools"], SEED)["passed"]


def test_numbers_inside_tool_result_strings_count_as_backing(qset):
    q = _q(qset, "Q16")
    a = Answer("Bambu X1C #2 is in maintenance.",
               [ToolCall("get_printer_status", {}, [{"name": "Bambu X1C #2", "status": "maintenance"}])])
    assert score_question(q, a, qset["read_tools"], SEED)["passed"]


def test_num_canonical_weight():
    assert Num(Decimal("8.5"), "kg", 1).canonical() == (Decimal("8500.0"), "g")
