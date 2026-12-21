import logging

from error_reporting import report_error


def test_report_error_returns_message_for_ui():
    assert report_error("Analyzer submit", ValueError("bad input")) == "bad input"


def test_report_error_logs_context_and_traceback(caplog):
    try:
        raise RuntimeError("boom")
    except RuntimeError as exc:
        with caplog.at_level(logging.ERROR):
            report_error("Certificate generation", exc)

    record = caplog.records[-1]
    assert record.levelno == logging.ERROR
    assert "Certificate generation" in record.getMessage()
    assert "boom" in record.getMessage()
    assert record.exc_info is not None
    assert record.exc_info[1] is not None
