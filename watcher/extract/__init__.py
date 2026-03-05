from watcher.extract.links import extract_links, extract_domains
from watcher.extract.params import extract_params
from watcher.extract.words import extract_words
from watcher.extract.secrets import extract_secrets


def extract_all(html: str, url: str = "") -> dict:
    """Run all extractors on HTML content. Returns combined results."""
    return {
        "links": extract_links(html, url),
        "domains": extract_domains(html, url),
        "params": extract_params(html, url),
        "words": extract_words(html, url),
        "secrets": extract_secrets(html),
    }
