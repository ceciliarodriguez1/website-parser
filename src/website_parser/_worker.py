"""Read one web page in a separate process.

The main program starts this module, sends the HTML on standard input and
reads one JSON reply. If the page makes this process stop or run for too
long, the main program ends this process and stays safe.

This module reads the page as data only. It does not run scripts, load
images, open links or download other files.
"""

import json
import sys
from html.parser import HTMLParser

MAX_TEXT_CHARS = 60_000
MAX_DATA_CHARS = 60_000
MAX_BLOCK_CHARS = 1_000_000
MAX_DEPTH = 25
MEMORY_LIMIT_BYTES = 2 * 1024**3
RECIPE_DATA_TYPE = "application/ld+json"

# The program does not read the content of these elements.
SKIP = {
    "script", "style", "noscript", "template", "svg", "iframe", "object",
    "embed", "canvas", "select", "textarea",
}
# These elements never have an end tag.
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
# A new line starts before and after these elements.
BLOCK = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl",
    "dt", "fieldset", "figcaption", "footer", "form", "h1", "h2", "h3",
    "h4", "h5", "h6", "header", "hr", "li", "main", "nav", "ol", "p",
    "pre", "section", "table", "td", "th", "tr", "ul",
}


def _limit_memory() -> None:
    """Set a memory limit. Some systems (for example macOS) ignore this limit."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    except Exception:
        pass


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title: list[str] = []
        self.blocks: list[str] = []
        self._block: list[str] | None = None
        self._skip: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            if tag in BLOCK and not self._skip:
                self.parts.append("\n")
            return
        if self._skip:
            self._skip.append(tag)
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "script":
            kind = (dict(attrs).get("type") or "").strip().lower()
            if kind == RECIPE_DATA_TYPE:
                self._block = []
        if tag in SKIP:
            self._skip.append(tag)
        elif tag in BLOCK:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in BLOCK and not self._skip:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            return
        if self._skip:
            # Go back to the matching start tag. Ignore an end tag with no start tag.
            if tag in self._skip:
                while self._skip.pop() != tag:
                    pass
            if tag == "script" and self._block is not None:
                self.blocks.append("".join(self._block))
                self._block = None
            return
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._block is not None:
            self._block.append(data)
        elif self._in_title:
            self.title.append(data)
        elif not self._skip:
            self.parts.append(data)


def _is_recipe(value) -> bool:
    kind = value.get("@type")
    kinds = kind if isinstance(kind, list) else [kind]
    return any(isinstance(item, str) and item.lower() == "recipe" for item in kinds)


def _find_recipes(value, found: list, depth: int = 0) -> None:
    """Find the recipe objects in the data block of a page."""
    if depth > MAX_DEPTH:
        return
    if isinstance(value, list):
        for child in value:
            _find_recipes(child, found, depth + 1)
    elif isinstance(value, dict):
        if _is_recipe(value):
            found.append(value)
            return
        for child in value.values():
            if isinstance(child, (dict, list)):
                _find_recipes(child, found, depth + 1)


def _clean_text(parts: list[str]) -> str:
    lines = (" ".join(line.split()) for line in "".join(parts).splitlines())
    return "\n".join(line for line in lines if line)


def read(data: bytes, charset: str | None) -> dict:
    try:
        html = data.decode(charset or "utf-8", errors="replace")
    except LookupError:
        html = data.decode("utf-8", errors="replace")
    page = _Page()
    page.feed(html)
    page.close()

    recipes: list = []
    for block in page.blocks:
        if len(block) > MAX_BLOCK_CHARS:
            continue
        try:
            _find_recipes(json.loads(block, strict=False), recipes)
        except (ValueError, RecursionError):
            continue
    recipe_data = json.dumps(recipes, ensure_ascii=False) if recipes else ""

    text = _clean_text(page.parts)
    cut = len(text) > MAX_TEXT_CHARS or len(recipe_data) > MAX_DATA_CHARS
    return {
        "ok": True,
        "title": " ".join("".join(page.title).split())[:300],
        "text": text[:MAX_TEXT_CHARS],
        "recipe_data": recipe_data[:MAX_DATA_CHARS],
        "cut": cut,
    }


def main() -> int:
    _limit_memory()
    charset = sys.argv[1] if len(sys.argv) > 1 else None
    data = sys.stdin.buffer.read()
    try:
        reply = read(data, charset)
    except MemoryError:
        reply = {"ok": False, "error": "The page needs too much memory."}
    except RecursionError:
        reply = {"ok": False, "error": "The page is damaged: its structure is too deep."}
    except Exception as error:  # A damaged page can cause many types of error.
        reply = {"ok": False, "error": f"The page is damaged or not valid ({type(error).__name__})."}
    sys.stdout.write(json.dumps(reply))
    return 0


if __name__ == "__main__":
    sys.exit(main())
