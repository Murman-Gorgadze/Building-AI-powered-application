from evals import benchmark
from src import providers


def an_item(answer="RESERVE", judge=None):
    return {"answer": answer, "judge": judge}


def test_a_busy_supplier_is_counted_apart_from_a_wrong_answer():
    report = {"answer_model": "m", "judge_model": "j", "passed": 1, "total": 3, "items": [
        an_item(judge={"score": 1.0, "reason": "supported"}),
        an_item(judge={"score": 0.0, "reason": "the judge could not be reached (429)"}),
        an_item(answer="The model is unavailable (429). Run ...")]}
    lines = [{"feature": "act", "ok": True, "tokens_in": 900, "tokens_out": 30},
             {"feature": "act", "ok": False, "tokens_in": 0, "tokens_out": 0},
             {"feature": "judge", "ok": True, "tokens_in": 5000, "tokens_out": 5000}]     # not the product's cost
    r = benchmark.summary(report, [1.0, 2.0, 9.0], lines, "the judge could not be reached", "The model is unavailable")
    assert (r["unreachable"], r["median_s"], r["tokens_in"], r["tokens_out"]) == (2, 2.0, 300, 10)


def test_the_table_prices_a_question_and_keeps_each_runs_own_date(monkeypatch):
    monkeypatch.setitem(providers.PRICES, "a/paid", (1.0, 10.0))
    base = {"judge_model": "j", "passed": 9, "total": 10, "unreachable": 0, "median_s": 3.0,
            "tokens_in": 2000, "tokens_out": 100}
    text = benchmark.table({"one": {**base, "model": "a/paid", "measured": "2026-12-23"},
                            "two": {**base, "model": "someone/new", "measured": "2026-12-24"}})
    assert "| one | a/paid | $3.00 | 9/10 | 3.0 s | 2026-12-23 |" in text
    assert "| two | someone/new | not in PRICES | 9/10 | 3.0 s | 2026-12-24 |" in text


def test_an_unknown_path_is_refused_before_any_run(capsys):
    assert benchmark.main(["chaep"]) == 2
    assert "cheap" in capsys.readouterr().err


def test_a_regrade_changes_the_grades_and_nothing_else():
    row = {"passed": 3, "total": 2, "judge_model": "old", "unreachable": 0, "median_s": 5.5, "measured": "2026-12-23"}
    report = {"passed": 1, "total": 2, "judge_model": "new", "items": [an_item(), an_item(answer="The model is unavailable (429)")]}
    out = benchmark.regrade(row, report, "the judge could not be reached", "The model is unavailable")
    assert out == {**row, "passed": 1, "judge_model": "new", "unreachable": 1}
