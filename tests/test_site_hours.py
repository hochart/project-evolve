import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import site_builder  # noqa: E402


@pytest.mark.parametrize("request_text, hours", [
    ("Open Tuesday to Saturday, 9 to 6.", [("Tuesday to Saturday", "9 to 6")]),
    ("Mon-Fri 8:30am - 5pm, Saturday 9-12", [("Mon-Fri", "8:30am - 5pm"), ("Saturday", "9-12")]),
    ("We are open daily from 7 to 19", [("Daily", "7 to 19")]),
    ("Ouvert mardi au samedi, 9h à 18h30", [("Mardi au samedi", "9h à 18h30")]),
    ("Sun cream costs 12 to 20 dollars", []), ("Call 2345 6789 on Monday", []), ("A bakery with 3 to 5 tables", [])])
def test_hours(request_text, hours):
    assert [(h["day"], h["open"]) for h in site_builder._opening_hours(request_text)] == hours
