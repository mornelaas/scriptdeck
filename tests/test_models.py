import pytest

from scriptdeck.models import ScriptStatus, can_transition


@pytest.mark.parametrize(
    "current, new",
    [
        # same status
        (ScriptStatus.LISTO, ScriptStatus.LISTO),
        (ScriptStatus.PUBLICADO, ScriptStatus.PUBLICADO),
        # one step forward
        (ScriptStatus.IDEA, ScriptStatus.BORRADOR),
        (ScriptStatus.GRABADO, ScriptStatus.PUBLICADO),
        # one step backward
        (ScriptStatus.BORRADOR, ScriptStatus.IDEA),
    ],
)
def test_allowed_transitions(current: ScriptStatus, new: ScriptStatus) -> None:
    assert can_transition(current, new)


@pytest.mark.parametrize(
    "current, new",
    [
        # leaving published
        (ScriptStatus.PUBLICADO, ScriptStatus.GRABADO),
        # more than one step forward
        (ScriptStatus.IDEA, ScriptStatus.LISTO),
        # more than one step backward
        (ScriptStatus.GRABADO, ScriptStatus.BORRADOR),
    ],
)
def test_forbidden_transitions(current: ScriptStatus, new: ScriptStatus) -> None:
    assert not can_transition(current, new)
