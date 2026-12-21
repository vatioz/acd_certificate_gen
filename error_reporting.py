import logging

logger = logging.getLogger("certgen")


def configure_logging() -> None:
    """Send application logs to stderr (visible in the App Service log stream). Safe to call on every rerun."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def report_error(context: str, exc: BaseException) -> str:
    """Log the full traceback server-side and return the message to show in the UI."""
    logger.error("%s failed: %s", context, exc, exc_info=exc)
    return str(exc)
