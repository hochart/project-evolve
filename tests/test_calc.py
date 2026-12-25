import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import calc  # noqa: E402

SAID = calc.numbers("bill 240, 10% service, 9% tax, 72 85 95, 500 bottles in 24, 30 June 2027, 90 days, 1 March 2027, 8.40 for 750")


@pytest.mark.parametrize("calculation, result", [
    ("240 * (1 + 10/100) * (1 + 9/100)", "287.76"), ("average(72, 85, 95)", "84"), ("(72 + 85 + 95) / 3", "84"), ("round_up(500 / 24)", "21"),
    ("8.40 / (750/1000)", "11.20"), ('add_days("2027-06-30", -90)', "Thursday 1 April 2027"), ('weekday("2027-03-01")', "Monday"),
    ('days_between("2027-03-01", "2027-06-30")', "121")])
def test_results(calculation, result):
    assert calc.show(calc.work_out(calculation, SAID)) == result


@pytest.mark.parametrize("calculation", [
    "999 * 240", "240 / 0", "240 ** 9", "__import__('os').system('x')", "(240).real", "[240]", '"a" * 240', "240 if 1 else 9",
    'add_days("2027-05-06", 90)', 'weekday("2027-03-01") + 1', "average()", "", "open('x')", "lambda: 1"])
def test_refused(calculation):
    with pytest.raises(calc.Unusable):
        calc.work_out(calculation, SAID)


def test_numbers():
    assert {1374.0, 28500.0, 3.5} <= set(calc.numbers("1,374 and 28 500, 12 kg à 3,50"))


def test_text_work_is_left_alone():
    assert not calc.worth_asking("Summarise in 2 points: sales grew 12%, costs 4%")
    assert calc.worth_asking("A bill is 240 plus 10%. How much?")


def test_wrong_reply_is_noticed():
    r = [{"label": "To pay", "calculation": "240 × (1 + 10%)", "result": "264"}, {"label": "Tax", "calculation": "240 × 9÷100", "result": "21.60"}]
    q = "A bill is 240 plus 10%, and 9% tax?"
    assert calc.contradicts(r, "You pay 270", q)
    assert calc.contradicts(r, "You pay 264 and 23 tax", q)
    assert not calc.contradicts(r, "You pay 264.", q)
