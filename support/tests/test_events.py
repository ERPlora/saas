"""The events of support are named as the platform's: ``<app>.<entity>.<fact>``."""

from support import events


def test_a_message_of_either_side_has_one_event():
    assert events.ALL == [events.MESSAGE_ADDED] == ["support.message.added"]
