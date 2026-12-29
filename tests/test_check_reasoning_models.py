"""The models of the comparison and the variant each one is asked with."""

from scripts.check_reasoning_models import MODELS


def test_haiku_is_asked_with_and_without_reasoning():
    assert MODELS["haiku-thinking"][0] == MODELS["haiku-plain"][0]
    assert MODELS["haiku-thinking"][1] != MODELS["haiku-plain"][1]
    assert len(MODELS) == 7
