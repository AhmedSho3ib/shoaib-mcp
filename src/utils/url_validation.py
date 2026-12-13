"""Shared URL validation utilities."""

import ipaddress
import re
from urllib.parse import urlsplit


_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_NUMERIC_ADDRESS_LABEL_RE = re.compile(r"^(?:[0-9]+|0x[0-9a-f]+)$", re.IGNORECASE)
_RESERVED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".test",
    ".invalid",
    ".example",
    ".arpa",
    ".home",
    ".lan",
    ".corp",
    ".intranet",
    ".onion",
)
_RESERVED_HOSTS = {
    "localhost",
    "metadata.google",
    "metadata.google.internal",
}


def validate_public_http_url(url: str) -> str:
    """Validate an HTTP(S) URL and reject local or reserved destinations."""
    if not isinstance(url, str) or not url or url != url.strip():
        raise ValueError("page_url must be a valid public HTTP or HTTPS URL.")
    if any(ord(character) <= 32 or ord(character) == 127 for character in url):
        raise ValueError("page_url must not contain whitespace or control characters.")

    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError("page_url is malformed or contains an invalid port.") from None

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS page URLs are allowed.")
    if not parsed.netloc or not hostname:
        raise ValueError("page_url must include a valid hostname.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("page_url must not contain embedded credentials.")
    if parsed.netloc.endswith(":"):
        raise ValueError("page_url must use a valid network port.")
    if port == 0:
        raise ValueError("page_url must use a valid network port.")

    hostname = hostname[:-1] if hostname.endswith(".") else hostname
    try:
        ascii_hostname = hostname.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ValueError("page_url contains an invalid hostname.") from None

    if (
        not ascii_hostname
        or ascii_hostname in _RESERVED_HOSTS
        or ascii_hostname.endswith(_RESERVED_HOST_SUFFIXES)
    ):
        raise ValueError("Local and reserved hostnames are not allowed.")

    try:
        address = ipaddress.ip_address(ascii_hostname)
    except ValueError:
        labels = ascii_hostname.split(".")
        if (
            len(ascii_hostname) > 253
            or len(labels) < 2
            or any(not _HOST_LABEL_RE.fullmatch(label) for label in labels)
            or not any(character.isalpha() for character in labels[-1])
        ):
            raise ValueError("page_url must include a valid public hostname.") from None
        if all(_NUMERIC_ADDRESS_LABEL_RE.fullmatch(label) for label in labels):
            raise ValueError("Non-standard numeric IP address formats are not allowed.")
    else:
        if not address.is_global:
            raise ValueError("Local, private, link-local, and reserved IP addresses are not allowed.")

    return url
