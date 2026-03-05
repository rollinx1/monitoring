import re
from urllib.parse import urljoin, urlparse

# ---------------------------------------------------------------------------
# Chunking config — split large responses to avoid regex performance issues
# ---------------------------------------------------------------------------
LARGE_RESPONSE_THRESHOLD = 50000  # 50KB
CHUNK_SIZE = 40000  # 40KB chunks
CHUNK_OVERLAP = 5000  # 5KB overlap to catch patterns spanning boundaries

# ---------------------------------------------------------------------------
# Encoding normalization — decode common URL/HTML/JS-encoded characters
# ---------------------------------------------------------------------------
_DECODE_SLASH = re.compile(r"&#x2f;|&#0?2f;?|%2f|\\u002f|\\\\u002f|\\/", re.IGNORECASE)
_DECODE_COLON = re.compile(r"&#x3a;|&#0?3a;?|%3a|\\u003a|\\\\u003a", re.IGNORECASE)
_DECODE_AMP = re.compile(r"%26|&amp;|&#0?38;|\\u0026|\\\\u0026|\\x26|\x26", re.IGNORECASE)
_DECODE_EQ = re.compile(r"%3d|&equals;|&#0?61;|\\u003d|\\\\u003d|\\x3d|\x3d", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Standard web file extensions (for matching file-like paths)
# ---------------------------------------------------------------------------
_FILE_EXTS = (
    r"php|php3|php5|asp|aspx|ashx|cfm|cgi|pl|jsp|jspx|json|js|action|html|xhtml|htm|"
    r"bak|do|txt|wsdl|wadl|xml|xls|xlsx|bin|conf|config|bz2|bzip2|gzip|tar\.gz|tgz|"
    r"log|src|zip|js\.map"
)

# Non-standard file extensions (broader match for path-based patterns)
_FILE_EXTS_NONSTANDARD = r"|css|svg|ico|png|jpg|jpeg|gif|webp|woff|woff2|ttf|eot|pdf"

# ---------------------------------------------------------------------------
# Main link extraction regex (ported from xnLinkFinder)
# ---------------------------------------------------------------------------
_LINK_PATTERN = re.compile(
    # Boundary: start of line, or preceded by quote/whitespace/newline
    r"(?:(?<=^)|(?<=\"|'|\n|\r|\s))"
    r"("
    # 1. Full URLs with protocol (scheme://domain/path or //domain/path)
    r"(?:[a-zA-Z]{1,10}://|//)([^\"'/\s]{1,255}\.[a-zA-Z]{2,24}|localhost)[^\"'\n\s]{0,255}"
    r"|"
    # 2. Relative paths: #/, ../, ./
    r"(?:#?/|\.\./|\./)[^\"'><,;| *()(%%$^/\\\[\]][^\"'><,;|()\s]{1,255}"
    r"|"
    # 3. File paths with extensions (path/to/file.ext)
    r"[a-zA-Z0-9_\-/]{1,}/[a-zA-Z0-9_\-/.]{1,255}\.(?:[a-zA-Z]{1,4}"
    + _FILE_EXTS_NONSTANDARD
    + r")(?:[?|/][^\"|']{0,1000}|)"
    r"|"
    # 4. Standalone files with known extensions (file.ext?query)
    r"[a-zA-Z0-9_\-.]{1,255}\.(?:" + _FILE_EXTS + r")(?:\?[^\"|^']{0,255}|)"
    r")"
    # Boundary: end of line, or followed by quote/whitespace/newline
    r"(?=$|\"|'|\n|\r|\s)",
    re.MULTILINE,
)

# robots.txt directives
_ROBOTS_DISALLOW = re.compile(r"(?:^Disallow:\s)([^\$\n]{0,500})", re.MULTILINE)
_ROBOTS_ALLOW = re.compile(r"(?:^Allow:\s)([^\$\n]{0,500})", re.MULTILINE)

# Domain= from cookies
_DOMAIN_COOKIE = re.compile(r"(?<= Domain=)[^\";']{0,500}")

# URLs inside HTML/XML angle brackets: <https://example.com/path>
_TAG_URL = re.compile(r"(?<=<)https?://[^>\n]{0,1000}")

# Quoted relative paths like "/path/to/thing" or '/api/endpoint?foo=bar'
_QUOTED_PATH = re.compile(
    r"""(?:"|')(/[a-zA-Z0-9_\-/.?&=#%@:~!$*+,;(){}\[\]]{2,})(?:"|')"""
)

# Quoted multi-segment paths: "segment/segment/file.ext" or "path/path/?query"
_QUOTED_SEGMENTS = re.compile(
    r"""(?:"|')([A-Za-z0-9_-]+/)+[A-Za-z0-9_-]+(\.[A-Za-z0-9]{2,}|/?(\?|#)[A-Za-z0-9_\-&=\[\]]{0,500})(?:"|')"""
)

# AWS/Azure XML key extraction: <Key>some/path/here</Key>
_XML_KEY = re.compile(r"(?<=<Key>)[^<]{1,500}</Key>")

# SourceMap references in JS: //# sourceMappingURL=file.js.map
_SOURCEMAP = re.compile(r"(?<=sourceMappingURL=)\S+", re.IGNORECASE)

# Domains in text (for subdomain/host discovery) — includes unicode support
_DOMAIN_PATTERN = re.compile(
    r"(?:[a-zA-Z0-9%\u0080-\uFFFF_-]+\.){1,5}[a-zA-Z0-9%\u0080-\uFFFF_-]+\.[a-zA-Z]{2,24}"
    r"(?:/[^\s\"'<>()\[\]{}]{0,500})?"
)

# Base64 pattern — large base64 strings cause regex hangs
_BASE64_LARGE = re.compile(r"eyJ[a-zA-Z0-9+/]+(?:=|\b|\n)")

# Closing XML tag in link (for cleanup)
_CLOSING_TAG = re.compile(r"</")

# ---------------------------------------------------------------------------
# Junk prefixes and content-type prefixes to skip
# ---------------------------------------------------------------------------
_JUNK_PREFIXES = (
    "javascript:", "mailto:", "data:", "tel:", "blob:",
    "vbscript:", "about:", "chrome:", "file:",
)

_CONTENT_TYPE_PREFIXES = (
    "application/", "image/", "model/", "video/", "audio/", "text/",
)

# Default link exclusions (domains and paths that are noise)
_DEFAULT_EXCLUSIONS = {
    ".css", ".jpg", ".jpeg", ".png", ".svg", ".img", ".gif", ".mp4", ".flv",
    ".ogv", ".webm", ".webp", ".mov", ".mp3", ".m4a", ".m4p", ".scss",
    ".tif", ".tiff", ".ttf", ".otf", ".woff", ".woff2", ".bmp", ".ico",
    ".eot", ".htc", ".rtf", ".swf", ".image", ".wav", ".gltf", ".pict",
    ".svgz", ".eps", ".midi", ".mid", ".avif",
    "w3.org", "doubleclick.net", "youtube.com", ".vue", "jquery",
    "bootstrap", "font", "jsdelivr.net", "vimeo.com", "pinterest.com",
    "facebook", "linkedin", "twitter", "instagram", "google",
    "mozilla.org", "jibe.com", "schema.org", "schemas.microsoft.com",
    "wordpress.org", "w.org", "wix.com", "parastorage.com", "whatwg.org",
    "polyfill", "typekit.net", "schemas.openxmlformats.org",
    "openweathermap.org", "openoffice.org", "reactjs.org", "angularjs.org",
    "java.com", "purl.org", "/image", "/img", "/css", "/wp-json",
    "/wp-content", "/wp-includes", "/theme", "/audio", "/captcha", "/font",
    "node_modules", "xmlns.com", "rdfs.org", "ogp.me", "newrelic.com",
    "optimizely.com",
}


# ---------------------------------------------------------------------------
# Body preparation
# ---------------------------------------------------------------------------

def _clean_body(text: str) -> str:
    """Strip large base64 strings that can hang regex, normalize encodings."""
    def _replace_b64(m):
        return "" if len(m.group(0)) > 10000 else m.group(0)

    text = _BASE64_LARGE.sub(_replace_b64, text)
    return text


def _decode_encodings(text: str) -> str:
    """Normalize common URL/HTML/JS encodings in text."""
    text = _DECODE_SLASH.sub("/", text)
    text = _DECODE_COLON.sub(":", text)
    text = _DECODE_AMP.sub("&", text)
    text = _DECODE_EQ.sub("=", text)
    # HTML entities
    text = text.replace("&quot;", '"').replace("&nbsp;", " ")
    text = text.replace("&#34;", '"').replace("%22", '"')
    text = text.replace("\x22", '"').replace("\u0022", '"')
    return text


# ---------------------------------------------------------------------------
# Bracket stripping
# ---------------------------------------------------------------------------

def _strip_unbalanced_brackets(link: str) -> str:
    """
    Strip from the first unbalanced closing bracket, and remove
    trailing unmatched opening brackets. Handles (), [], {}.
    """
    brackets = {"(": ")", "[": "]", "{": "}"}
    opening = brackets.keys()
    closing = brackets.values()
    stack = []
    last_valid = len(link)

    for i, c in enumerate(link):
        if c in opening:
            stack.append((c, i))
        elif c in closing:
            if stack and brackets[stack[-1][0]] == c:
                stack.pop()
            else:
                last_valid = i
                break

    # If there are unmatched opening brackets, cut at the first one
    if stack:
        last_valid = min(last_valid, stack[0][1])

    return link[:last_valid]


# ---------------------------------------------------------------------------
# Link cleanup
# ---------------------------------------------------------------------------

def _clean_link(raw: str) -> str:
    """Clean up a raw extracted link string."""
    link = raw.strip()
    link = link.strip("\"'\n\r( ")

    # Remove escaped newlines/carriage returns
    link = link.replace("\\n", "").replace("\\r", "")
    # Unescape dots
    link = link.replace("\\.", ".")

    # Strip surrounding quotes/newlines if both sides match
    if len(link) > 2:
        first, last = link[0], link[-1]
        if first in ('"', "'", "\n", "\r") and last in ('"', "'", "\n", "\r"):
            link = link[1:-1]

    # Trailing cleanup
    link = link.rstrip("\\")
    link = link.rstrip(">;")
    link = link.rstrip(";")
    link = link.rstrip(",")
    link = link.rstrip(">")

    # Backtick: remove everything from backtick onwards
    if "`" in link:
        link = link.split("`")[0]

    # Unbalanced brackets
    if link:
        link = _strip_unbalanced_brackets(link)

    # Closing XML tag: strip from </ onwards
    if link and _CLOSING_TAG.search(link):
        link = link.split("</", 1)[0]

    # Leading dot: if starts with . but second char isn't . or /, remove the dot
    if len(link) > 1 and link[0] == "." and link[1] not in (".", "/"):
        link = link[1:]

    # Normalize post-extraction encodings
    link = link.replace("&amp;", "&")
    link = link.replace("\\x26", "&").replace("\\u0026", "&")
    link = link.replace("&#38;", "&")
    link = link.replace("&equals;", "=")
    link = link.replace("\\x3d", "=").replace("\\u003d", "=")
    link = link.replace("&#61;", "=")

    return link


# ---------------------------------------------------------------------------
# Filtering
# ---------------------------------------------------------------------------

def _is_useful(url: str) -> bool:
    """Filter out junk URLs."""
    if not url or len(url) < 2:
        return False

    # Multi-line = false positive
    if url.count("\n") > 1:
        return False

    # Must be printable
    if not url.isprintable():
        return False

    # No whitespace
    if re.search(r"\s", url):
        return False

    # Must contain at least one alphanumeric char
    if not re.search(r"[0-9a-zA-Z]", url):
        return False

    # Escaped backslash patterns (regex noise)
    if re.search(r"\\[sS]", url):
        return False

    # Hash fragments (but allow #/ for Angular routes)
    if url.startswith("#") and not url.startswith("#/"):
        return False

    # Junk scheme prefixes
    lower = url.lower()
    for p in _JUNK_PREFIXES:
        if lower.startswith(p):
            return False

    # Content-type prefixes
    for p in _CONTENT_TYPE_PREFIXES:
        if lower.startswith(p):
            return False

    # Other junk starts
    if url.startswith(("$", "\\", "/=", "-", "...")):
        return False

    return True


def _check_exclusions(url: str) -> bool:
    """Check if URL matches the default exclusion list. Returns True if excluded."""
    url_lower = url.split("?")[0].lower()
    for exc in _DEFAULT_EXCLUSIONS:
        if exc in url_lower:
            return True
    return False


# ---------------------------------------------------------------------------
# Chunked regex extraction
# ---------------------------------------------------------------------------

def _regex_findall_chunked(pattern, text: str) -> list[str]:
    """Run regex on text, chunking if large to avoid performance issues."""
    if len(text) <= LARGE_RESPONSE_THRESHOLD:
        return [m.group(0) for m in pattern.finditer(text)]

    all_matches = set()
    chunk_start = 0
    text_len = len(text)

    while chunk_start < text_len:
        chunk_end = min(chunk_start + CHUNK_SIZE, text_len)
        chunk = text[chunk_start:chunk_end]

        for m in pattern.finditer(chunk):
            all_matches.add(m.group(0))

        chunk_start += CHUNK_SIZE - CHUNK_OVERLAP

    return list(all_matches)


# ---------------------------------------------------------------------------
# Main extraction
# ---------------------------------------------------------------------------

def extract_links(html: str, base_url: str = "") -> list[dict]:
    """
    Extract links from HTML/JS/text content.
    Returns list of dicts with keys: url, host, path, type, external.
    """
    # Prepare body
    body = _clean_body(html)
    body = _decode_encodings(body)

    base_parsed = urlparse(base_url) if base_url else None
    seen = set()
    results = []

    def _add(raw_url: str, link_type: str = "link"):
        url = _clean_link(raw_url)
        if not url or not _is_useful(url):
            return

        # Check against exclusion list
        if _check_exclusions(url):
            return

        # Resolve relative URLs
        if base_url and not url.startswith(("http://", "https://", "//")):
            url = urljoin(base_url, url)

        # Normalize protocol-relative
        if url.startswith("//"):
            url = "https:" + url

        try:
            parsed = urlparse(url)
        except ValueError:
            return

        # Dedupe by full URL
        if url in seen:
            return
        seen.add(url)

        external = False
        if base_parsed and parsed.netloc:
            external = parsed.netloc != base_parsed.netloc

        results.append({
            "url": url,
            "host": parsed.netloc,
            "path": parsed.path,
            "type": link_type,
            "external": external,
        })

    # --- Main regex extraction (chunked for large responses) ---
    for raw in _regex_findall_chunked(_LINK_PATTERN, body):
        _add(raw)

    # --- Quoted paths in JS/HTML attributes ---
    for m in _QUOTED_PATH.finditer(body):
        _add(m.group(1))

    # --- Quoted multi-segment paths ---
    for m in _QUOTED_SEGMENTS.finditer(body):
        _add(m.group(0).strip("\"'"))

    # --- robots.txt directives ---
    for m in _ROBOTS_ALLOW.finditer(body):
        _add(m.group(1).strip(), "robots")
    for m in _ROBOTS_DISALLOW.finditer(body):
        _add(m.group(1).strip(), "robots")

    # --- Domain= from cookies ---
    for m in _DOMAIN_COOKIE.finditer(body):
        val = m.group(0).strip()
        if val:
            _add(val, "cookie")

    # --- URLs inside <angle brackets> ---
    for m in _TAG_URL.finditer(body):
        _add(m.group(0), "tag")

    # --- AWS/Azure <Key>path</Key> ---
    for m in _XML_KEY.finditer(body):
        val = m.group(0).replace("</Key>", "").strip()
        if val:
            _add(val, "xml-key")

    # --- SourceMap references ---
    for m in _SOURCEMAP.finditer(body):
        val = m.group(0).strip()
        if val:
            _add(val, "sourcemap")

    return results


def extract_domains(html: str, base_url: str = "") -> list[str]:
    """Extract unique domain names from text, with unicode support."""
    base_host = urlparse(base_url).netloc if base_url else ""
    seen = set()
    domains = []

    for match in _DOMAIN_PATTERN.finditer(html):
        domain = match.group(0).split("/")[0].lower().strip(".")
        if domain and domain not in seen and domain != base_host:
            seen.add(domain)
            domains.append(domain)

    return domains
