from scriptdeck.models import ScriptStatus, can_transition


def test_can_move_one_step_forward() -> None:
    assert can_transition(ScriptStatus.IDEA, ScriptStatus.BORRADOR)


def test_can_move_one_step_backward() -> None:
    assert can_transition(ScriptStatus.BORRADOR, ScriptStatus.IDEA)


def test_cannot_move_more_than_one_step_forward() -> None:
    assert not can_transition(ScriptStatus.IDEA, ScriptStatus.GRABADO)


def test_cannot_move_a_script_from_published_status() -> None:
    assert not can_transition(ScriptStatus.PUBLICADO, ScriptStatus.GRABADO)
