"""Email validation service: syntax check, common domain typo detection, and DNS MX lookup."""

from functools import lru_cache
import re
from typing import Tuple

import dns.exception
import dns.resolver

EMAIL_REGEX = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)

# Common domain typos seen in scraped YouTube channel descriptions.
DOMAIN_TYPO_MAP = {
    "gmial.com": "gmail.com",
    "gamil.com": "gmail.com",
    "gmai.com": "gmail.com",
    "gmal.com": "gmail.com",
    "gnail.com": "gmail.com",
    "gmail.co": "gmail.com",
    "gmail.con": "gmail.com",
    "gmail.cm": "gmail.com",
    "yaho.com": "yahoo.com",
    "yahooo.com": "yahoo.com",
    "yhoo.com": "yahoo.com",
    "yahoo.con": "yahoo.com",
    "hotmal.com": "hotmail.com",
    "hotmai.com": "hotmail.com",
    "hotmial.com": "hotmail.com",
    "hotmail.con": "hotmail.com",
    "outlok.com": "outlook.com",
    "outloo.com": "outlook.com",
    "outlook.con": "outlook.com",
    "iclod.com": "icloud.com",
    "icoud.com": "icloud.com",
    "protonmal.com": "protonmail.com",
}


def normalize_email(email: str) -> str:
    """Trim whitespace and lowercase an email address for consistent deduplication."""
    return (email or "").strip().lower()


@lru_cache(maxsize=512)
def has_mx_record(domain: str) -> bool:
    """Verify via DNS that the domain has at least one MX (mail exchanger) record."""
    try:
        resolver = dns.resolver.Resolver()
        resolver.lifetime = 3.0
        answers = resolver.resolve(domain, "MX")
        return len(answers) > 0
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.NoNameservers):
        return False
    except dns.exception.DNSException:
        # On transient network/timeout errors, avoid false-negatives by treating as reachable.
        return True


def validate_email(email: str, check_mx: bool = True) -> Tuple[str, str]:
    """Validate an email address and return (email_status, suggested_correction).

    Possible statuses: 'valid', 'typo_suspected', 'invalid_syntax', 'no_mx'.
    """
    cleaned = normalize_email(email)
    if not cleaned or not EMAIL_REGEX.match(cleaned):
        return "invalid_syntax", ""

    local_part, domain = cleaned.rsplit("@", 1)
    if domain in DOMAIN_TYPO_MAP:
        corrected = f"{local_part}@{DOMAIN_TYPO_MAP[domain]}"
        return "typo_suspected", corrected

    if check_mx and not has_mx_record(domain):
        return "no_mx", ""

    return "valid", ""
