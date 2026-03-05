import re
from urllib.parse import urlparse

_WORD_PATTERN = re.compile(r"\b[a-zA-Z][a-zA-Z0-9_-]{2,}\b")

# HTML comments
_HTML_COMMENT = re.compile(r"<!--(.*?)-->", re.DOTALL)

# Strip HTML tags to get visible text
_HTML_TAG = re.compile(r"<[^>]+>")
_SCRIPT_STYLE = re.compile(r"<(?:script|style)[^>]*>.*?</(?:script|style)>", re.DOTALL | re.IGNORECASE)

# img alt text
_IMG_ALT = re.compile(r"""<img\b[^>]*\balt\s*=\s*["']([^"']+)["']""", re.IGNORECASE)

# Common stop words to filter out
STOP_WORDS = frozenset({
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
    "her", "was", "one", "our", "out", "has", "his", "how", "its", "may",
    "new", "now", "old", "see", "way", "who", "did", "get", "got", "let",
    "say", "she", "too", "use", "been", "call", "come", "each", "from",
    "have", "here", "high", "into", "just", "like", "long", "look", "make",
    "many", "more", "most", "much", "must", "name", "need", "next", "only",
    "over", "part", "some", "such", "take", "than", "that", "them", "then",
    "they", "this", "time", "very", "what", "when", "will", "with", "work",
    "year", "your", "about", "after", "also", "back", "been", "being",
    "could", "every", "first", "found", "going", "great", "group", "house",
    "know", "large", "later", "learn", "never", "other", "place", "point",
    "right", "shall", "since", "small", "state", "still", "their", "there",
    "these", "thing", "think", "those", "three", "under", "water", "where",
    "which", "while", "world", "would", "write", "above", "along", "begin",
    "below", "between", "both", "does", "done", "down", "even", "given",
    "good", "keep", "last", "left", "life", "line", "live", "made", "mean",
    "might", "move", "much", "number", "off", "open", "order", "own",
    "people", "play", "put", "read", "real", "same", "seem", "show",
    "side", "tell", "text", "turn", "upon", "used", "using", "want",
    "well", "went", "were", "will", "word",
    # HTML/CSS/JS noise
    "div", "span", "class", "style", "width", "height", "color", "font",
    "size", "type", "value", "none", "block", "inline", "flex", "grid",
    "auto", "left", "right", "top", "bottom", "margin", "padding",
    "border", "display", "position", "background", "content", "hidden",
    "visible", "overflow", "relative", "absolute", "fixed", "center",
    "var", "let", "const", "function", "return", "true", "false", "null",
    "undefined", "document", "window", "string", "number", "object",
    "array", "boolean", "prototype", "constructor", "length", "index",
    "push", "pop", "map", "filter", "foreach", "element", "event",
    "target", "parent", "child", "node", "list", "item", "data",
    "error", "catch", "try", "throw", "new", "delete", "typeof",
    "instanceof", "void", "break", "case", "continue", "default",
    "else", "export", "import", "switch", "while",
})


def extract_words(html: str, url: str = "", min_length: int = 3, max_length: int = 40) -> list[str]:
    """
    Extract meaningful words from HTML content.
    Returns deduplicated list of words.
    """
    seen = set()
    words = []

    def _add(word: str):
        w = word.strip().strip("'\"").lower()
        if len(w) < min_length or len(w) > max_length:
            return
        if w in STOP_WORDS or w in seen:
            return
        if not any(c.isalpha() for c in w):
            return
        seen.add(w)
        words.append(w)

    # 1. Visible text (strip scripts/styles, then tags)
    text = _SCRIPT_STYLE.sub(" ", html)
    text = _HTML_TAG.sub(" ", text)
    for match in _WORD_PATTERN.finditer(text):
        _add(match.group())

    # 2. HTML comments
    for match in _HTML_COMMENT.finditer(html):
        for word_match in _WORD_PATTERN.finditer(match.group(1)):
            _add(word_match.group())

    # 3. Image alt text
    for match in _IMG_ALT.finditer(html):
        for word_match in _WORD_PATTERN.finditer(match.group(1)):
            _add(word_match.group())

    # 4. Path words from URL
    if url:
        parsed = urlparse(url)
        for segment in parsed.path.split("/"):
            if segment:
                # Split on common delimiters
                for part in re.split(r"[-_.]", segment):
                    _add(part)

    return words
