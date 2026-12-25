import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import brain  # noqa: E402


def computer(ram):
    return {"apple_silicon": True, "ram_gb": ram, "vram_gb": 0, "disk_free_gb": 200.0}


@pytest.mark.parametrize("said, purpose", [
    ("I answer clients by email", "writing"), ("coding", "code"), ("I read contracts all day", "facts"), ("invoices and budgets", "sums"),
    ("translate letters into French", "translate"), ("a bit of everything", "all"), ("banana", "")])
def test_purpose(said, purpose):
    assert brain.purpose_of(said) == purpose


def test_pick_fits_the_computer():
    for ram in (8, 16, 24, 64):
        for purpose in brain.PURPOSES:
            pick = brain.best(purpose, computer(ram), [])
            assert pick is None or brain.node_setup.rate_model({"size_gb": brain._size(pick)}, computer(ram), 200) == "good"


def test_no_room_no_pick():
    assert brain.best("writing", {**computer(24), "disk_free_gb": 2.0}, []) is None


def test_every_model_has_a_size_and_a_valid_name():
    for m in brain.library():
        assert m["size_gb"] > 0 and brain.node_setup.model_list._ID.fullmatch(m["id"]), m
    for ids in brain.CATALOG["worth_trying"].values():
        assert all(brain._size(i) for i in ids)


def test_unknown_names_are_refused():
    assert not brain.known("../../x")
    with pytest.raises(ValueError):
        brain.exact_size("someone/else:1b")
