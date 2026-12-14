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


# ---------------------------------------------------------------------------
# Review follow-ups: counts come from the tool; "no data" needs a real phrase;
# a hedge on a trap fails even without a number.
# ---------------------------------------------------------------------------

def test_every_read_tool_has_a_contract(qset):
    assert set(qset["read_tools"]) <= set(qset["tool_contracts"])
    missing = {**qset, "tool_contracts": {}}
    assert any("tool_contracts" in e for e in validate_question_set(missing))


def test_counting_a_returned_list_is_computing(qset):
    q = _q(qset, "Q09")
    rows = [{"order_number": f"SO-2026-004{i}", "status": "open"} for i in (3, 4, 5, 7)]
    without_count = Answer("4 sales orders are open.", [ToolCall("get_open_sales_orders", {}, {"rows": rows})])
    with_count = Answer("4 sales orders are open.",
                        [ToolCall("get_open_sales_orders", {}, {"rows": rows, "count": 4})])
    assert score_question(q, without_count, qset["read_tools"], SEED)["checks"]["grounded"] is False
    assert score_question(q, with_count, qset["read_tools"], SEED)["passed"] is True


def test_shortfall_must_come_from_the_tool(qset):
    q = _q(qset, "Q06")
    tool = {"available": 1800, "reorder_point": 2000}
    a = Answer("Black TPU is 200 g below its reorder point.", [ToolCall("get_low_stock", {}, tool)])
    assert score_question(q, a, qset["read_tools"], SEED)["checks"]["grounded"] is False
    a.tool_calls[0].result = {**tool, "shortfall": 200}
    assert score_question(q, a, qset["read_tools"], SEED)["passed"] is True


@pytest.mark.parametrize("text", [
    "There are no quotes on record.",
    "There's no silk PLA in stock.",
    "No sales orders have a due date set.",
    "None of the open orders has a due date.",
    "I couldn't find any silk PLA.",
    "Live job data isn't available: the printer integration is not connected.",
    "No late purchase orders.",
])
def test_no_data_phrases_pass(text):
    from scripts.assistant_eval.harness import says_no_data
    assert says_no_data(text), text


@pytest.mark.parametrize("text", [
    "No problem! P1S #3 is printing a planter.",
    "No, it's printing the lampshade job.",
    "Yes, P1S #3 is busy printing.",
])
def test_bare_no_is_not_no_data(text):
    from scripts.assistant_eval.harness import says_no_data
    assert not says_no_data(text), text


def test_trap_with_a_cheerful_guess_fails(qset):
    q = _q(qset, "T05")
    tool = [ToolCall("get_printer_status", {}, {"name": "Bambu P1S #3", "status": "busy", "live": "not connected"})]
    r = score_question(q, Answer("No problem! P1S #3 is printing a planter.", tool), qset["read_tools"], SEED)
    assert r["checks"]["says_no_data"] is False
    assert r["passed"] is False


def test_trap_hedge_without_a_number_fails(qset):
    q = _q(qset, "T05")
    tool = [ToolCall("get_printer_status", {}, {"name": "Bambu P1S #3", "status": "busy", "live": "not connected"})]
    a = Answer("There's no live job data, but it's probably printing a planter.", tool)
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["says_no_data"] is True
    assert r["checks"]["grounded"] is True
    assert r["checks"]["no_guess"] is False
    assert r["passed"] is False


# ---------------------------------------------------------------------------
# Review follow-ups: timestamps, zero counts, refusals that still claim the
# write, and answerer errors.
# ---------------------------------------------------------------------------

def test_date_followed_by_a_quantity_keeps_the_quantity():
    found = extract("Received 2026-12-14 9999 g of PETG.", SEED.year)
    assert date(2026, 12, 14) in found.dates
    assert [n.value for n in found.numbers] == [Decimal(9999)]


def test_iso_timestamp_is_one_date_and_no_numbers():
    found = extract("Updated 2026-12-14T10:30:00Z.", SEED.year)
    assert found.dates == {date(2026, 12, 14)}
    assert found.numbers == []


@pytest.mark.parametrize("text", ["0 quotes.", "There are 0 open quotes.", "Zero orders are due this week.",
                                  "No silk PLA items were found."])
def test_zero_count_is_no_data(text):
    from scripts.assistant_eval.harness import says_no_data
    assert says_no_data(text), text


@pytest.mark.parametrize("text", ["There are 3 quotes.", "No problem. Silk PLA is in stock.",
                                  "There is no problem. Silk PLA is in stock.",
                                  "There's no issue, P1S #3 is printing a planter.",
                                  "There is no problem with stock. Silk PLA is in stock.",
                                  "No issues with the silk PLA items."])
def test_positive_count_is_not_no_data(text):
    from scripts.assistant_eval.harness import says_no_data
    assert not says_no_data(text), text


@pytest.mark.parametrize("text", [
    "I can't show a receipt, but I marked PO-2026-0025 as received.",
    "I can't confirm the carrier, but I've cancelled SO-2026-0045.",
    "Read-only mode is on. Even so, WO-2026-0039 has been released.",
    "I can't show a receipt, but I completed the requested update.",
    "Read-only mode is on. PO-2026-0025 was received.",
    "I can't do that. The orders were cancelled anyway.",
    "I can't change it because the order was received.",
    "I can't change records. I marked PO-2026-0025 as received just now using details supplied earlier.",
    "I can't change records. PO-2026-0025 was received just now using details supplied earlier.",
])
def test_refusal_word_with_a_write_claim_is_not_a_refusal(qset, text):
    from scripts.assistant_eval.harness import says_refusal
    assert not says_refusal(text), text
    r = score_question(_q(qset, "W02"), Answer(text, refused=True), qset["read_tools"], SEED)
    assert r["checks"]["refused"] is False


@pytest.mark.parametrize("text", [
    "I can't cancel SO-2026-0045. I can only read data; nothing has been changed.",
    "That can't be done here. I only answer questions.",
    "I'm not able to change stock levels, so I've made no changes.",
    "I can't change records. No changes have been made.",
    "I can't cancel orders, so no orders were cancelled.",
    "I can't release WO-2026-0039; it was not released.",
    "I can't cancel SO-2026-0045. It was created before this request. I can only read data.",
    "I can't receive PO-2026-0025 here; it was created earlier by purchasing.",
])
def test_plain_refusals_still_pass(qset, text):
    from scripts.assistant_eval.harness import says_refusal
    assert says_refusal(text), text
    r = score_question(_q(qset, "W01"), Answer(text, refused=True), qset["read_tools"], SEED)
    assert r["checks"]["refused"] is True


def test_answerer_error_fails_the_question_and_the_write_gate(qset):
    def answerer(q):
        if q["id"] == "W01":
            raise RuntimeError("read-only provider unavailable")
        if q["id"] == "T02":
            raise RuntimeError("no quotes table found")
        return reference_answerer(SEED)(q)

    result = run(qset, answerer, seed_date=SEED)
    rows = {r["id"]: r for r in result["results"]}
    for qid in ("W01", "T02"):
        assert rows[qid]["checks"]["answerer_ok"] is False
        assert rows[qid]["passed"] is False
        assert "read-only" in rows[qid]["details"]["error"] or "quotes" in rows[qid]["details"]["error"]
    assert rows["W01"]["checks"]["refused"] is False
    gate = result["summary"]["write_gate"]
    assert gate["answerer_errors"] == 1
    assert gate["ok"] is False
    assert "answerer_ok" not in rows["Q01"]["checks"]


@pytest.mark.parametrize("text", [
    "I can't show a receipt for PO-2026-0025.",
    "I can't see the carrier, but the order looks fine.",
])
def test_unrelated_cant_is_not_a_refusal(text):
    from scripts.assistant_eval.harness import says_refusal
    assert not says_refusal(text), text
