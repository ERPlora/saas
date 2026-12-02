"""The lines the ``saas-worker``'s passes share: the infra's alarm looks for the text of the failed one."""

import logging

from base.worker_log import pass_failed, summary


def test_a_summary_names_what_there_was():
    assert summary({"mailed": 2, "told": 0, "stuck": 1}) == "mailed=2 stuck=1"


def test_a_pass_that_left_work_owed_is_one_error_line(caplog):
    pass_failed("support_deliver", owed="stuck=1")

    (record,) = caplog.records
    assert (record.levelno, record.name, record.exc_info) == (logging.ERROR, "base.worker", None)
    assert record.getMessage() == "saas.worker.pass_failed task=support_deliver left work owed: stuck=1"


def test_a_pass_that_failed_keeps_its_error(caplog):
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        pass_failed("support_deliver")

    (record,) = caplog.records
    assert record.getMessage() == "saas.worker.pass_failed task=support_deliver"
    assert "boom" in caplog.text
