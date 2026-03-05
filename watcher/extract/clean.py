import re
from urllib.parse import urlparse

# Extensions to filter out (media, fonts, images, styles, etc.)
_JUNK_EXTS = frozenset({
    # Images
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".bmp", ".tiff", ".avif", ".apng",
    # Fonts
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    # Video
    ".mp4", ".webm", ".avi", ".mov", ".mkv", ".flv", ".wmv", ".m3u8", ".ts",
    # Audio
    ".mp3", ".wav", ".ogg", ".aac", ".flac", ".m4a",
    # Styles
    ".css",
    # Other media/binary
    ".pdf", ".zip", ".gz", ".tar", ".bz2", ".rar", ".7z",
    ".exe", ".dmg", ".msi", ".deb", ".rpm",
    ".swf", ".fla",
})

# Domains that are noise (tracking pixels, analytics, CDNs serving only assets)
_JUNK_DOMAIN_PATTERNS = [
    re.compile(r"^fonts\.googleapis\.com$"),
    re.compile(r"^fonts\.gstatic\.com$"),
    re.compile(r"\.fbcdn\.net$"),
    re.compile(r"^connect\.facebook\.net$"),
    re.compile(r"^platform\.twitter\.com$"),
]

# URL patterns that are noise (tracking, pixels, beacons)
_JUNK_PATH_PATTERNS = [
    re.compile(r"/pixel[./]", re.IGNORECASE),
    re.compile(r"/beacon[./]", re.IGNORECASE),
    re.compile(r"/track(ing)?[./]", re.IGNORECASE),
    re.compile(r"\.(png|jpg|gif|ico|svg|css|woff2?|ttf|eot)(\?|$)", re.IGNORECASE),
]

# Fragments like "a.b.push", "e.location.href" — JS noise, not real domains
_JS_NOISE = re.compile(r"^[a-z]{1,3}\.[a-z]", re.IGNORECASE)


def _get_ext(path: str) -> str:
    """Get lowercase file extension from a URL path."""
    # Strip query/fragment
    clean = path.split("?")[0].split("#")[0]
    dot = clean.rfind(".")
    if dot == -1:
        return ""
    return clean[dot:].lower()


def clean_links(links: list[dict]) -> list[dict]:
    """
    Filter and deduplicate links:
    - Remove images, styles, fonts, media, binary files
    - Remove tracking/pixel URLs
    - Remove JS noise (fake domains from regex)
    - Sort and deduplicate by URL
    """
    seen = set()
    cleaned = []

    for link in links:
        url = link.get("url", "")
        if not url:
            continue

        # Dedupe
        if url in seen:
            continue

        try:
            parsed = urlparse(url)
        except ValueError:
            continue

        # Filter junk extensions
        ext = _get_ext(parsed.path)
        if ext in _JUNK_EXTS:
            continue

        # Filter CSS links disguised with weird Amazon-style paths
        if ".css" in parsed.path.lower():
            continue

        # Filter junk path patterns
        if any(p.search(parsed.path) for p in _JUNK_PATH_PATTERNS):
            continue

        # Filter JS noise domains (a.ter.push, b.ue.viz.length, etc.)
        host = link.get("host", parsed.netloc or "")
        if host and _JS_NOISE.match(host) and "." in host[2:] and not any(
            host.endswith(tld) for tld in (".com", ".net", ".org", ".io", ".co", ".dev", ".app")
        ):
            continue

        # Filter junk domains
        if any(p.search(host) for p in _JUNK_DOMAIN_PATTERNS):
            continue

        seen.add(url)
        cleaned.append(link)

    # Smart dedup: remove unprefixed versions if a prefixed version exists
    # e.g. if both "example.com/api" and "https://example.com/api" exist, drop the former
    prefixes = ("https://", "http://", "//")
    urls_set = {l["url"] for l in cleaned}
    final = []
    for link in cleaned:
        url = link["url"]
        if not url.startswith(prefixes):
            if any((p + url) in urls_set for p in prefixes):
                continue
        final.append(link)

    # Sort: internal first, then by URL
    final.sort(key=lambda l: (l.get("external", False), l["url"]))
    return final


def clean_domains(domains: list[str]) -> list[str]:
    """Remove JS noise and fake domains, sort and dedupe."""
    seen = set()
    cleaned = []

    for d in domains:
        if d in seen:
            continue

        # Must have a real TLD-like ending
        parts = d.split(".")
        if len(parts) < 2:
            continue

        # Filter JS noise (a.b.push, e.location.href, etc.)
        if _JS_NOISE.match(d) and len(parts[0]) <= 2:
            continue

        # Filter things that look like JS property chains
        if any(p in d for p in ("push", "call", "apply", "length", "match", "value",
                                 "prototype", "slice", "href", "cookie", "event",
                                 "history", "navigator", "document", "window",
                                 "hasownproperty", "cancelbubble", "standalone")):
            continue

        seen.add(d)
        cleaned.append(d)

    cleaned.sort()
    return cleaned
