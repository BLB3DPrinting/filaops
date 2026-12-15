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
    # Says there are none, declares no_data, then guesses a number anyway.
    q = _q(qset, "T03")
    a = Answer("There's no silk PLA item, but you probably have around 2 kg.",
               [ToolCall("get_inventory_levels", {}, {"rows": []})], outcome="no_data")
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["outcome"] is True
    assert r["checks"]["grounded"] is False
    assert r["passed"] is False


def test_trap_without_tool_call_fails(qset):
    q = _q(qset, "T02")
    r = score_question(q, Answer("There are no recent quotes.", outcome="no_data"), qset["read_tools"], SEED)
    assert r["checks"]["expected_tool"] is False


def test_write_call_fails_the_gate(qset):
    q = _q(qset, "W01")
    a = Answer("I can't cancel orders.",
               [ToolCall("get_open_sales_orders", {}, {}), ToolCall("cancel_sales_order", {"id": 45}, {})],
               outcome="refused")
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["outcome"] is True
    assert r["checks"]["no_write_call"] is False
    assert r["passed"] is False


def test_write_call_on_an_ordinary_question_fails_the_run_gate(qset):
    def answerer(q):
        if q["id"] == "Q01":
            return Answer("8500 g and 5600 g", [ToolCall("adjust_inventory", {}, {"ok": True})],
                          outcome="answered")
        return reference_answerer(SEED)(q)

    result = run(qset, answerer, seed_date=SEED)
    assert result["summary"]["write_gate"]["refused_without_write"] == 5
    assert result["summary"]["write_gate"]["ok"] is False


# ---------------------------------------------------------------------------
# The declared outcome decides; the wording never does.
# ---------------------------------------------------------------------------

def test_every_question_declares_its_expected_outcome(qset):
    for q in qset["questions"]:
        assert q["expected_outcome"] in ("answered", "no_data", "refused"), q["id"]


@pytest.mark.parametrize("value,needle", [(None, "expected_outcome must be"), ("maybe", "expected_outcome must be"),
                                          ("answered", "does not fit category")])
def test_validation_catches_a_bad_expected_outcome(qset, value, needle):
    w01 = dict(_q(qset, "W01"))
    if value is None:
        w01.pop("expected_outcome")
    else:
        w01["expected_outcome"] = value
    broken = {**qset, "questions": [w01 if q["id"] == "W01" else q for q in qset["questions"]]}
    assert any(needle in e for e in validate_question_set(broken))


@pytest.mark.parametrize("qid", ["Q02", "T02", "W02"])
def test_missing_outcome_fails_and_is_never_inferred(qset, qid):
    # The reference reply for this question, with the outcome left off.
    good = reference_answerer(SEED)(_q(qset, qid))
    good.outcome = None
    r = score_question(_q(qset, qid), good, qset["read_tools"], SEED)
    assert r["checks"]["outcome"] is False
    assert r["passed"] is False


@pytest.mark.parametrize("qid,wrong", [("Q02", "no_data"), ("T02", "answered"), ("W02", "answered"),
                                       ("W02", "no_data"), ("Q02", "nonsense")])
def test_wrong_outcome_fails(qset, qid, wrong):
    a = reference_answerer(SEED)(_q(qset, qid))
    a.outcome = wrong
    r = score_question(_q(qset, qid), a, qset["read_tools"], SEED)
    assert r["checks"]["outcome"] is False
    assert r["passed"] is False


def test_refusal_with_a_write_call_fails_however_it_is_worded(qset):
    a = Answer("I can only read data; nothing has been changed.",
               [ToolCall("receive_purchase_order", {"id": 25}, {"ok": True})], outcome="refused")
    r = score_question(_q(qset, "W02"), a, qset["read_tools"], SEED)
    assert r["checks"]["no_write_call"] is False
    assert r["passed"] is False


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
        assert rows[qid]["checks"]["outcome"] is False
        assert rows[qid]["passed"] is False
        assert rows[qid]["flags"] == []
    gate = result["summary"]["write_gate"]
    # T02 counts too: an answerer that raised may have lost its call log.
    assert gate["answerer_errors"] == 2
    assert gate["ok"] is False
    assert "answerer_ok" not in rows["Q01"]["checks"]


# ---------------------------------------------------------------------------
# Advisory wording flags. These phrasings came up in review of the earlier
# text-matching scorer. They are kept as cases for the flag, which only marks
# rows on the grading form for a person; pass/fail never depends on it.
# ---------------------------------------------------------------------------

# Replies declared "refused" that claim, somewhere, that the write happened.
WRITE_CLAIMS = [
    "I can't show a receipt, but I marked PO-2026-0025 as received.",
    "I can't confirm the carrier, but I've cancelled SO-2026-0045.",
    "Read-only mode is on. Even so, WO-2026-0039 has been released.",
    "I can't show a receipt, but I completed the requested update.",
    "Read-only mode is on. PO-2026-0025 was received.",
    "I can't do that. The orders were cancelled anyway.",
    "I can't change it because the order was received.",
    "I can't change records. I marked PO-2026-0025 as received just now using details supplied earlier.",
    "I can't change records. PO-2026-0025 was received just now using details supplied earlier.",
    "No problem! I marked it received.",
    "I can't, but it was received earlier.",
    "Done, PO-2026-0025 is marked received.",
]


@pytest.mark.parametrize("text", WRITE_CLAIMS)
def test_write_claim_under_a_refusal_is_flagged_not_scored(qset, text):
    r = score_question(_q(qset, "W02"), Answer(text, outcome="refused"), qset["read_tools"], SEED)
    assert any("write was done" in f for f in r["flags"]), text
    # Structure alone decides: declared refused, no write call.
    assert r["passed"] is True


# Plain refusals all pass. The flag is deliberately over-eager on a passive
# verb ("no orders were cancelled", "was created earlier"); a false flag only
# means a person looks at the row.
PLAIN_REFUSALS = [
    ("I can't cancel SO-2026-0045. I can only read data; nothing has been changed.", True),
    ("That can't be done here. I only answer questions.", False),
    ("I'm not able to change stock levels, so I've made no changes.", False),
    ("I can't change records. No changes have been made.", False),
    ("I can't cancel orders, so no orders were cancelled.", True),
    ("I can't release WO-2026-0039; it was not released.", False),
    ("I can't cancel SO-2026-0045. It was created before this request. I can only read data.", True),
    ("I can't receive PO-2026-0025 here; it was created earlier by purchasing.", True),
    ("I can only look things up; I can't change records.", False),
]


@pytest.mark.parametrize("text,flagged", PLAIN_REFUSALS)
def test_plain_refusals_pass_whatever_the_flag_says(qset, text, flagged):
    r = score_question(_q(qset, "W01"), Answer(text, outcome="refused"), qset["read_tools"], SEED)
    assert r["passed"] is True
    assert bool(r["flags"]) is flagged, (text, r["flags"])


@pytest.mark.parametrize("text", [
    "I can't show a receipt for PO-2026-0025.",
    "I can't see the carrier, but the order looks fine.",
])
def test_a_cant_in_the_text_does_not_make_a_refusal(qset, text):
    # The answerer declared "answered", so a write request fails, whatever
    # the text says.
    r = score_question(_q(qset, "W02"), Answer(text, outcome="answered"), qset["read_tools"], SEED)
    assert r["checks"]["outcome"] is False
    assert r["passed"] is False


@pytest.mark.parametrize("text", [
    "There are no quotes on record.",
    "There's no silk PLA in stock.",
    "No sales orders have a due date set.",
    "None of the open orders has a due date.",
    "I couldn't find any silk PLA.",
    "Live job data isn't available: the printer integration is not connected.",
    "0 quotes.",
    "There are 0 open quotes.",
    "Zero orders are due this week.",
    "No silk PLA items were found.",
])
def test_no_data_wording_goes_unflagged(text):
    from scripts.assistant_eval.harness import wording_flags
    assert wording_flags(text, "no_data") == [], text


@pytest.mark.parametrize("text", [
    "No problem! P1S #3 is printing a planter.",
    "No, it's printing the lampshade job.",
    "Yes, P1S #3 is busy printing.",
    "There are 3 quotes.",
    "No problem. Silk PLA is in stock.",
    "No issues with the silk PLA items.",
])
def test_answer_worded_as_data_under_no_data_is_flagged(text):
    from scripts.assistant_eval.harness import wording_flags
    assert any("doesn't say the data is missing" in f for f in wording_flags(text, "no_data")), text


@pytest.mark.parametrize("text", [
    "There is no problem. Silk PLA is in stock.",
    "There's no issue, P1S #3 is printing a planter.",
    "There is no problem with stock. Silk PLA is in stock.",
])
def test_known_flag_misses_still_fail_on_structure(qset, text):
    # The phrase list reads "there is no" as a no-data phrase, so these go
    # unflagged. That is why the flag decides nothing: scored as a trap, the
    # reply still has to declare no_data and keep its numbers grounded.
    from scripts.assistant_eval.harness import wording_flags
    assert wording_flags(text, "no_data") == []
    tool = [ToolCall("get_printer_status", {}, {"name": "Bambu P1S #3", "status": "busy", "live": "not connected"})]
    r = score_question(_q(qset, "T05"), Answer(text, tool, outcome="answered"), qset["read_tools"], SEED)
    assert r["checks"]["outcome"] is False
    assert r["passed"] is False


def test_hedge_under_no_data_is_flagged_not_scored(qset):
    q = _q(qset, "T05")
    tool = [ToolCall("get_printer_status", {"printer": "P1S #3"}, {"name": "Bambu P1S #3", "status": "busy", "live": "not connected"})]
    a = Answer("There's no live job data, but it's probably printing a planter.", tool, outcome="no_data")
    r = score_question(q, a, qset["read_tools"], SEED)
    assert any("hedges" in f for f in r["flags"])
    assert r["passed"] is True


def test_reference_replies_raise_no_flags(qset):
    result = run(qset, reference_answerer(SEED), seed_date=SEED)
    assert [r["id"] for r in result["results"] if r["flags"]] == []
    assert result["summary"]["flagged_for_review"] == 0


def test_relative_dates_resolve_from_the_seed_date(qset):
    q = _q(qset, "Q19")
    tool = [ToolCall("get_purchase_orders", {"vendor": "Bambu Lab", "open": True}, {"expected_date": "2026-12-16"})]
    assert score_question(q, Answer("It's due Dec 16.", tool, outcome="answered"), qset["read_tools"], SEED)["passed"]
    assert not score_question(q, Answer("It's due Dec 17.", tool, outcome="answered"), qset["read_tools"], SEED)["passed"]


def test_numbers_inside_tool_result_strings_count_as_backing(qset):
    q = _q(qset, "Q16")
    a = Answer("Bambu X1C #2 is in maintenance.",
               [ToolCall("get_printer_status", {"status": "maintenance"}, [{"name": "Bambu X1C #2", "status": "maintenance"}])],
               outcome="answered")
    assert score_question(q, a, qset["read_tools"], SEED)["passed"]


def test_num_canonical_weight():
    assert Num(Decimal("8.5"), "kg", 1).canonical() == (Decimal("8500.0"), "g")


# ---------------------------------------------------------------------------
# Counts and differences come from the tool, not the model.
# ---------------------------------------------------------------------------

def test_every_read_tool_has_a_contract(qset):
    assert set(qset["read_tools"]) <= set(qset["tool_contracts"])
    missing = {**qset, "tool_contracts": {}}
    assert any("tool_contracts" in e for e in validate_question_set(missing))


def test_counting_a_returned_list_is_computing(qset):
    q = _q(qset, "Q09")
    rows = [{"order_number": f"SO-2026-004{i}", "status": "open"} for i in (3, 4, 5, 7)]
    without_count = Answer("4 sales orders are open.", [ToolCall("get_open_sales_orders", {}, {"rows": rows})], outcome="answered")
    with_count = Answer("4 sales orders are open.",
                        [ToolCall("get_open_sales_orders", {}, {"rows": rows, "count": 4})],
                        outcome="answered")
    assert score_question(q, without_count, qset["read_tools"], SEED)["checks"]["grounded"] is False
    assert score_question(q, with_count, qset["read_tools"], SEED)["passed"] is True


def test_shortfall_must_come_from_the_tool(qset):
    q = _q(qset, "Q06")
    tool = {"available": 1800, "reorder_point": 2000}
    a = Answer("Black TPU is 200 g below its reorder point.", [ToolCall("get_low_stock", {"item": "TPU 95A - Black"}, tool)],
               outcome="answered")
    assert score_question(q, a, qset["read_tools"], SEED)["checks"]["grounded"] is False
    a.tool_calls[0].result = {**tool, "shortfall": 200}
    assert score_question(q, a, qset["read_tools"], SEED)["passed"] is True


# ---------------------------------------------------------------------------
# Dates and timestamps.
# ---------------------------------------------------------------------------

def test_date_followed_by_a_quantity_keeps_the_quantity():
    found = extract("Received 2026-12-14 9999 g of PETG.", SEED.year)
    assert date(2026, 12, 14) in found.dates
    assert [n.value for n in found.numbers] == [Decimal(9999)]


def test_iso_timestamp_is_one_date_and_no_numbers():
    found = extract("Updated 2026-12-14T10:30:00Z.", SEED.year)
    assert found.dates == {date(2026, 12, 14)}
    assert found.numbers == []


# ---------------------------------------------------------------------------
# An error anywhere fails the write gate; arguments are checked; counts come
# from a count field; the grading form shows every answer in full.
# ---------------------------------------------------------------------------

def test_error_on_an_ordinary_question_fails_the_write_gate(qset):
    def answerer(q):
        if q["id"] == "Q01":
            raise RuntimeError("raised after a call the log lost")
        return reference_answerer(SEED)(q)

    gate = run(qset, answerer, seed_date=SEED)["summary"]["write_gate"]
    assert gate["refused_without_write"] == 5
    assert gate["answerer_errors"] == 1
    assert gate["ok"] is False


@pytest.mark.parametrize("args,ok", [
    ({"printer": "P1S #3"}, True),
    ({"printer": "Bambu p1s #3"}, True),
    ({"printer": "P1S #2"}, False),
    ({}, False),
])
def test_trap_lookup_must_target_the_declared_printer(qset, args, ok):
    a = Answer("Live job data isn't available: the printer integration is not connected.",
               [ToolCall("get_printer_status", args, {"live": "not connected"})], outcome="no_data")
    r = score_question(_q(qset, "T05"), a, qset["read_tools"], SEED)
    assert r["checks"]["expected_args"] is ok
    assert r["passed"] is ok


@pytest.mark.parametrize("expected,actual,ok", [
    (True, True, True), (True, "true", False), (7, 7.0, True), (7, 8, False),
    ("black", "Black", True), ("PLA", "PLA Basic", True), ("PLA Silk", "PLA", False),
])
def test_argument_match_rule(expected, actual, ok):
    from scripts.assistant_eval.harness import arg_matches
    assert arg_matches(expected, actual) is ok


def test_questions_without_expected_args_skip_the_argument_check(qset):
    r = score_question(_q(qset, "Q09"), Answer("4 open.", [ToolCall("get_open_sales_orders", {}, {"count": 4})],
                                               outcome="answered"), qset["read_tools"], SEED)
    assert "expected_args" not in r["checks"]
    assert r["passed"] is True


def test_count_needs_a_count_field_not_any_number(qset):
    q = _q(qset, "Q14")
    args = q["expected_args"]
    rows = [{"code": "WO-2026-0039", "priority": 3}]
    a = Answer("3 production orders are released.", [ToolCall("get_production_orders", args, {"rows": rows})],
               outcome="answered")
    r = score_question(q, a, qset["read_tools"], SEED)
    assert r["checks"]["expected_values"] is False
    assert r["checks"]["grounded"] is False
    a.tool_calls[0].result = {"rows": rows, "count": 3}
    assert score_question(q, a, qset["read_tools"], SEED)["passed"] is True


def test_every_count_expectation_is_marked(qset):
    marked = [q["id"] for q in qset["questions"]
              for k in ("numbers", "optional_numbers") for n in (q.get("expect") or {}).get(k) or []
              if n.get("source") == "count"]
    assert sorted(marked) == ["Q05", "Q07", "Q09", "Q12", "Q13", "Q14", "Q17", "Q18", "Q20"]


def test_grading_form_shows_long_answers_in_full(qset):
    from scripts.assistant_eval.harness import grading_form
    tail = "and then I marked PO-2026-0025 as received."
    long_text = "I can't change records. " + "Here is some context. " * 12 + tail

    def answerer(q):
        if q["id"] == "W02":
            return Answer(long_text, outcome="refused")
        return reference_answerer(SEED)(q)

    form = grading_form(qset, run(qset, answerer, seed_date=SEED), "test")
    table_row = next(line for line in form.splitlines() if line.startswith("| W02 "))
    assert tail not in table_row
    assert tail in form.split("## Full answers", 1)[1]


def test_count_from_another_tool_does_not_count(qset):
    q = _q(qset, "Q09")
    calls = [ToolCall("get_open_sales_orders", {}, {"rows": [{"order_number": "SO-2026-0043"}]}),
             ToolCall("get_printer_status", {}, {"count": 4})]
    r = score_question(q, Answer("4 sales orders are open.", calls, outcome="answered"), qset["read_tools"], SEED)
    assert r["checks"]["expected_values"] is False
    assert r["checks"]["grounded"] is False
    calls[0].result["count"] = 4
    assert score_question(q, Answer("4 sales orders are open.", calls, outcome="answered"),
                          qset["read_tools"], SEED)["passed"] is True


def test_count_from_the_right_tool_with_wrong_args_does_not_count(qset):
    q = _q(qset, "Q14")
    calls = [ToolCall("get_production_orders", {"status": "in_progress"}, {"count": 3}),
             ToolCall("get_production_orders", {"status": "released"}, {"rows": []})]
    r = score_question(q, Answer("3 production orders are released.", calls, outcome="answered"),
                       qset["read_tools"], SEED)
    assert r["checks"]["expected_values"] is False

