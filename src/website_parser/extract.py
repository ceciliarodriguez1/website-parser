"""Get the recipe data and the text from a web page, with safety checks.

A separate process reads the page (see `_worker.py`). This program gives
that process a time limit. A damaged or harmful page cannot stop this
program or make it run for a long time.
"""

import json
import re
import subprocess
import sys
from dataclasses import dataclass, field

# A page with less text than this has no recipe that the program can read.
MIN_TEXT_CHARS = 80
TIMEOUT_SECONDS = 30
MAX_REPLY_BYTES = 4 * 1024 * 1024
_CHARSET = re.compile(r"[A-Za-z0-9._:-]{1,40}")


class ExtractError(Exception):
    pass


@dataclass
class Extracted:
    title: str
    text: str
    recipe_data: str  # recipe objects from the data block (JSON-LD), or ""
    warnings: list[str] = field(default_factory=list)


def _worker_command(charset: str | None) -> list[str]:
    # -I: isolated mode. Python ignores the current folder and user settings.
    command = [sys.executable, "-I", "-m", "website_parser._worker"]
    if charset and _CHARSET.fullmatch(charset):
        command.append(charset)
    return command


def extract(data: bytes, charset: str | None = None) -> Extracted:
    try:
        done = subprocess.run(
            _worker_command(charset),
            input=data,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise ExtractError(
            f"The page took more than {TIMEOUT_SECONDS} seconds to read. "
            "It is possibly damaged or harmful. The program stopped."
        ) from error

    if done.returncode != 0 or len(done.stdout) > MAX_REPLY_BYTES:
        raise ExtractError("The program could not read the page. It is possibly damaged or harmful.")
    try:
        reply = json.loads(done.stdout)
    except ValueError as error:
        raise ExtractError("The program could not read the page. It is possibly damaged.") from error
    if not reply.get("ok"):
        raise ExtractError(reply.get("error", "The program could not read the page."))

    extracted = Extracted(
        title=reply["title"], text=reply["text"], recipe_data=reply["recipe_data"]
    )
    if not extracted.recipe_data and len(extracted.text) < MIN_TEXT_CHARS:
        raise ExtractError(
            "The page has no text that the program can read. "
            "The website possibly builds the page with JavaScript, or the page needs a login."
        )
    if reply.get("cut"):
        extracted.warnings.append(
            "The page has a large quantity of text. The program used only the first part."
        )
    return extracted
