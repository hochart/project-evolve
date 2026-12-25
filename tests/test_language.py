import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import language  # noqa: E402


@pytest.mark.parametrize("text, name", [
    ("Who repairs the roof?", "English"), ("Is parking included?", "English"), ("Quand récupère-t-on le dépôt ?", "French"), ("¿Cuánto es la renta?", "Spanish"),
    ("Wer repariert das Dach?", "German"), ("Quem repara o telhado?", "Portuguese"), ("租金是多少", "Chinese"), ("家賃はいくらですか", "Japanese"), ("Deposit?", "")])
def test_language(text, name):
    assert language.of(text) == name
