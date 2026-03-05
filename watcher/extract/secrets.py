import re

# Each entry: (name, compiled regex, case_insensitive)
SECRET_PATTERNS: list[tuple[str, re.Pattern]] = [
    # Cloud providers
    ("AWS Access Key", re.compile(
        r"(?:^|[^A-Za-z0-9/+=])(AKIA[0-9A-Z]{16})(?:[^A-Za-z0-9/+=]|$)"
    )),
    ("AWS Secret Key", re.compile(
        r"(?:aws_secret_access_key|aws_secret_key|secret_access_key|secretaccesskey)"
        r"""['"]?\s*[:=]\s*['"]?([A-Za-z0-9/+=]{40})(?:[^A-Za-z0-9/+=]|$)""",
        re.IGNORECASE,
    )),
    ("Azure Storage Key", re.compile(
        r"DefaultEndpointsProtocol=https;AccountName=([A-Za-z0-9]{3,24});"
        r"AccountKey=([A-Za-z0-9+/=]{88})"
    )),
    ("DigitalOcean Token", re.compile(
        r"(?:^|[^A-Za-z0-9_])(dop_v1_[A-Fa-f0-9]{64})(?:[^A-Za-z0-9_]|$)"
    )),
    ("DigitalOcean OAuth", re.compile(
        r"(?:^|[^A-Za-z0-9_])(doo_v1_[A-Fa-f0-9]{64})(?:[^A-Za-z0-9_]|$)"
    )),

    # Code platforms
    ("GitHub Token", re.compile(
        r"(?:^|[^A-Za-z0-9_])"
        r"(ghp_[A-Za-z0-9]{36}|gho_[A-Za-z0-9]{36}|ghu_[A-Za-z0-9]{36}|"
        r"ghs_[A-Za-z0-9]{36}|ghr_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9]{22}_[A-Za-z0-9]{59})"
        r"(?:[^A-Za-z0-9_]|$)"
    )),
    ("NPM Token", re.compile(
        r"(?:^|[^A-Za-z0-9_-])(npm_[A-Za-z0-9]{36})(?:[^A-Za-z0-9_-]|$)"
    )),
    ("PyPI Token", re.compile(
        r"(?:^|[^A-Za-z0-9_-])(pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,})(?:[^A-Za-z0-9_-]|$)"
    )),

    # Google
    ("Google API Key", re.compile(
        r"(?:^|[^A-Za-z0-9_-])(AIza[A-Za-z0-9_-]{35})(?:[^A-Za-z0-9_-]|$)"
    )),
    ("Google OAuth", re.compile(
        r"(?:^|[^A-Za-z0-9_.-])"
        r"([0-9]+-[A-Za-z0-9_]{32}\.apps\.googleusercontent\.com)"
        r"(?:[^A-Za-z0-9_.-]|$)"
    )),

    # Auth tokens
    ("JWT", re.compile(
        r"(?:^|[^A-Za-z0-9_.-])"
        r"(eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})"
        r"(?:[^A-Za-z0-9_.-]|$)"
    )),
    ("Bearer Token", re.compile(
        r"""(?:bearer|authorization)['"]?\s*[:=]\s*['"]?(?:bearer\s+)?"""
        r"""([A-Za-z0-9_-]{20,})(?:['"\s,;]|$)""",
        re.IGNORECASE,
    )),
    ("Private Key", re.compile(
        r"-----BEGIN\s+(?:RSA\s+|DSA\s+|EC\s+|OPENSSH\s+|PGP\s+)?PRIVATE KEY(?:\s+BLOCK)?-----"
    )),

    # Communication platforms
    ("Slack Webhook", re.compile(
        r"https://hooks\.slack\.com/services/T[A-Za-z0-9]{8,}/B[A-Za-z0-9]{8,}/[A-Za-z0-9]{24}"
    )),
    ("Slack Token", re.compile(
        r"(?:^|[^A-Za-z0-9_-])(xox[baprs]-[A-Za-z0-9-]{10,})(?:[^A-Za-z0-9_-]|$)"
    )),
    ("Discord Webhook", re.compile(
        r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/[0-9]+/[A-Za-z0-9_-]+"
    )),
    ("Discord Bot Token", re.compile(
        r"(?:^|[^A-Za-z0-9._-])([MN][A-Za-z0-9]{23,}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,})"
        r"(?:[^A-Za-z0-9._-]|$)"
    )),

    # Payment
    ("Stripe Secret Key", re.compile(
        r"(?:^|[^A-Za-z0-9_])(sk_live_[A-Za-z0-9]{24,})(?:[^A-Za-z0-9_]|$)"
    )),
    ("Stripe Restricted Key", re.compile(
        r"(?:^|[^A-Za-z0-9_])(rk_live_[A-Za-z0-9]{24,})(?:[^A-Za-z0-9_]|$)"
    )),
    ("Square Access Token", re.compile(
        r"(?:^|[^A-Za-z0-9_-])(sq0atp-[A-Za-z0-9_-]{22})(?:[^A-Za-z0-9_-]|$)"
    )),
    ("Square OAuth Secret", re.compile(
        r"(?:^|[^A-Za-z0-9_-])(sq0csp-[A-Za-z0-9_-]{43})(?:[^A-Za-z0-9_-]|$)"
    )),
    ("Shopify Token", re.compile(
        r"(?:^|[^A-Za-z0-9_])"
        r"(shpat_[A-Fa-f0-9]{32}|shpca_[A-Fa-f0-9]{32}|shppa_[A-Fa-f0-9]{32})"
        r"(?:[^A-Za-z0-9_]|$)"
    )),

    # Email/Marketing
    ("SendGrid API Key", re.compile(
        r"(?:^|[^A-Za-z0-9._-])(SG\.[A-Za-z0-9_-]{22,}\.[A-Za-z0-9_-]{22,})(?:[^A-Za-z0-9._-]|$)"
    )),
    ("Mailchimp API Key", re.compile(
        r"(?:^|[^A-Za-z0-9-])([A-Fa-f0-9]{32}-us[0-9]{1,2})(?:[^A-Za-z0-9-]|$)"
    )),

    # Telecom
    ("Twilio API Key", re.compile(
        r"(?:^|[^A-Za-z0-9])(SK[A-Fa-f0-9]{32})(?:[^A-Za-z0-9]|$)"
    )),
    ("Twilio Account SID", re.compile(
        r"(?:^|[^A-Za-z0-9])(AC[A-Fa-f0-9]{32})(?:[^A-Za-z0-9]|$)"
    )),

    # Hosting
    ("Heroku API Key", re.compile(
        r"""(?:heroku[_-]?api[_-]?key|heroku[_-]?secret)['"]?\s*[:=]\s*['"]?"""
        r"""([A-Fa-f0-9]{8}-[A-Fa-f0-9]{4}-[A-Fa-f0-9]{4}-[A-Fa-f0-9]{4}-[A-Fa-f0-9]{12})"""
        r"""(?:['"\s,;]|$)""",
        re.IGNORECASE,
    )),

    # Databases
    ("MongoDB Connection", re.compile(
        r"mongodb(?:\+srv)?://[A-Za-z0-9_:%-]+@[A-Za-z0-9.-]+(?::[0-9]+)?(?:/[A-Za-z0-9_-]*)?"
        r"(?:\?[A-Za-z0-9_=&-]+)?"
    )),
    ("PostgreSQL Connection", re.compile(
        r"postgres(?:ql)?://[A-Za-z0-9_:%-]+@[A-Za-z0-9.-]+(?::[0-9]+)?/[A-Za-z0-9_-]+"
    )),
    ("MySQL Connection", re.compile(
        r"mysql://[A-Za-z0-9_:%-]+@[A-Za-z0-9.-]+(?::[0-9]+)?/[A-Za-z0-9_-]+"
    )),

    # Generic (last — catch-all patterns)
    ("Generic API Key", re.compile(
        r"""(?:api[_-]?key|apikey|api[_-]?secret|api[_-]?token)['"]?\s*[:=]\s*['"]?"""
        r"""([A-Za-z0-9_-]{16,64})(?:['"\s,;]|$)""",
        re.IGNORECASE,
    )),
    ("Generic Secret", re.compile(
        r"""(?:secret|password|passwd|pwd|token|credential)['"]?\s*[:=]\s*['"]?"""
        r"""([A-Za-z0-9_!@#$%^&*()+=/-]{8,64})(?:['"\s,;]|$)""",
        re.IGNORECASE,
    )),
]

# Max chunk size for processing large responses
_CHUNK_SIZE = 100_000


def extract_secrets(text: str) -> list[dict]:
    """
    Scan text for secrets and sensitive data.
    Returns list of dicts with keys: type, value.
    """
    seen = set()
    results = []

    # Process in chunks for large responses
    chunks = [text] if len(text) <= _CHUNK_SIZE else [
        text[i:i + _CHUNK_SIZE + 200]  # overlap to avoid splitting matches
        for i in range(0, len(text), _CHUNK_SIZE)
    ]

    for chunk in chunks:
        for name, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(chunk):
                # Get the most specific capture group, or full match
                value = ""
                for g in range(pattern.groups, 0, -1):
                    if match.group(g):
                        value = match.group(g)
                        break
                if not value:
                    value = match.group(0)

                value = value.strip()
                key = f"{name}|{value}"
                if key in seen:
                    continue
                seen.add(key)

                results.append({
                    "type": name,
                    "value": value,
                })

    return results
