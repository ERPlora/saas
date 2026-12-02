"""``base.wakeup.wake``: the ``NOTIFY`` that wakes the ``saas-worker``, heard once its transaction is committed."""

import pytest
from django.db import transaction

from base.wakeup import wake


@pytest.mark.django_db(transaction=True)
def test_the_channel_hears_it_after_the_commit_and_no_other_does(other_session):
    other_session.execute("LISTEN wakeup_probe")

    with transaction.atomic():
        wake("wakeup_probe")
        wake("another_channel")
        before = list(other_session.notifies(timeout=0.2, stop_after=1))
    after = list(other_session.notifies(timeout=2, stop_after=2))

    assert before == []
    assert [(notify.channel, notify.payload) for notify in after] == [("wakeup_probe", "")]
