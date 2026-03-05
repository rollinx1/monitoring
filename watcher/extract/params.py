import re
from urllib.parse import parse_qs, urlparse

# --- Query string parameters (from URLs) ---
# Matches ?key=, &key=, with various encodings
_QUERY_PARAM = re.compile(
    r"[?&]([a-zA-Z0-9_\-]{2,})=",
)

# --- JavaScript variable declarations ---
_JS_LET = re.compile(r"(?<=let\s)\s*([a-zA-Z$_][a-zA-Z0-9$_]*)(?=\s*[=;,\n])")
_JS_VAR = re.compile(r"(?<=var\s)\s*([a-zA-Z$_][a-zA-Z0-9$_]*)(?=\s*[=;,\n])")
_JS_CONST = re.compile(r"(?<=const\s)\s*([a-zA-Z$_][a-zA-Z0-9$_]*)(?=\s*[=;,\n])")

# --- JSON keys ---
_JSON_KEY = re.compile(r'"([a-zA-Z0-9$_.\-]{2,})"\s*:')

# --- XML/HTML tags ---
_XML_TAG = re.compile(r"<([a-zA-Z][a-zA-Z0-9_.\-]{1,}?)[\s>]")

# --- HTML input/form fields ---
_HTML_INPUT = re.compile(r"<(?:input|textarea|select|button)\b(.*?)>", re.IGNORECASE | re.DOTALL)
_INPUT_NAME = re.compile(r"""\bname\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_INPUT_ID = re.compile(r"""\bid\s*=\s*["']([^"']+)["']""", re.IGNORECASE)

# --- JS object/dict key extraction ---
_JS_OBJ_KEY = re.compile(r"""(?:['"]?)([a-zA-Z_$][a-zA-Z0-9_$.]*)(?:['"]?)\s*:""")

# --- data- attributes ---
_DATA_ATTR = re.compile(r"""\bdata-([a-zA-Z0-9\-]+)\s*=""", re.IGNORECASE)

# Skip these common non-parameter names
_SKIP_NAMES = frozenset({
    "div", "span", "script", "style", "link", "meta", "body", "html", "head",
    "form", "input", "button", "select", "textarea", "label", "option",
    "table", "tr", "td", "th", "thead", "tbody", "ul", "ol", "li",
    "img", "a", "p", "h1", "h2", "h3", "h4", "h5", "h6", "br", "hr",
    "nav", "header", "footer", "main", "section", "article", "aside",
    "true", "false", "null", "undefined", "function", "return", "this",
    "class", "type", "href", "src", "rel", "charset", "content",
})


def extract_params(html: str, url: str = "") -> list[dict]:
    """
    Extract parameters from HTML/JS/JSON content.
    Returns list of dicts with keys: name, type, value, source.
    Sources: query, body, json, js_var, data_attr
    """
    seen = set()
    results = []

    def _add(name: str, ptype: str, value: str = "", endpoint: str = ""):
        name = name.strip()
        if not name or len(name) < 2 or name.lower() in _SKIP_NAMES:
            return
        key = f"{ptype}|{name}"
        if key in seen:
            return
        seen.add(key)
        results.append({
            "name": name,
            "type": ptype,
            "value": value,
            "endpoint": endpoint,
        })

    # 1. Query string parameters from the URL itself
    if url:
        parsed = urlparse(url)
        for name, values in parse_qs(parsed.query).items():
            _add(name, "query", values[0], parsed.path)

    # 2. Query params found in HTML (href="...?key=val", src="...?key=val")
    for match in _QUERY_PARAM.finditer(html):
        _add(match.group(1), "query")

    # 3. HTML form input fields (name and id attributes)
    for input_match in _HTML_INPUT.finditer(html):
        attrs = input_match.group(1)
        name_match = _INPUT_NAME.search(attrs)
        if name_match:
            _add(name_match.group(1), "body")
        id_match = _INPUT_ID.search(attrs)
        if id_match:
            _add(id_match.group(1), "body")

    # 4. data- attributes
    for match in _DATA_ATTR.finditer(html):
        _add(match.group(1), "data_attr")

    # 5. JSON keys
    for match in _JSON_KEY.finditer(html):
        _add(match.group(1), "json")

    # 6. JavaScript variable names
    for pattern in (_JS_LET, _JS_VAR, _JS_CONST):
        for match in pattern.finditer(html):
            _add(match.group(1), "js_var")

    return results
