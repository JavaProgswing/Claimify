from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class SourcePolicy:
    tier: int
    authority: float
    primary: bool


SOURCE_POLICIES: dict[str, SourcePolicy] = {
    "rbi.org.in": SourcePolicy(1, 1.00, True),
    "sebi.gov.in": SourcePolicy(1, 1.00, True),
    "dgca.gov.in": SourcePolicy(1, 1.00, True),
    "mohfw.gov.in": SourcePolicy(1, 1.00, True),
    "who.int": SourcePolicy(1, 0.98, True),
    "iata.org": SourcePolicy(1, 0.95, True),
    "docs.python.org": SourcePolicy(1, 1.00, True),
    "python.org": SourcePolicy(1, 0.98, True),
    "gvanrossum.github.io": SourcePolicy(1, 1.00, True),
    "openjdk.org": SourcePolicy(1, 0.98, True),
    "oracle.com": SourcePolicy(2, 0.90, True),
    "reuters.com": SourcePolicy(2, 0.88, False),
    "apnews.com": SourcePolicy(2, 0.88, False),
    "bbc.com": SourcePolicy(2, 0.82, False),
    "britannica.com": SourcePolicy(3, 0.72, False),
    "wikipedia.org": SourcePolicy(3, 0.62, False),
    "reddit.com": SourcePolicy(5, 0.08, False),
    "quora.com": SourcePolicy(5, 0.06, False),
}
DEFAULT_POLICY = SourcePolicy(4, 0.35, False)


def normalize_domain(url: str) -> str:
    domain = (urlparse(url).hostname or "").lower().rstrip(".")
    return domain[4:] if domain.startswith("www.") else domain


def get_source_policy(url: str) -> SourcePolicy:
    domain = normalize_domain(url)
    if not domain:
        return SourcePolicy(5, 0.0, False)
    for registered_domain, policy in SOURCE_POLICIES.items():
        if domain == registered_domain or domain.endswith(f".{registered_domain}"):
            return policy
    if domain.endswith(".gov.in") or domain.endswith(".gov"):
        return SourcePolicy(1, 0.96, True)
    if domain.endswith(".int"):
        return SourcePolicy(1, 0.92, True)
    if domain.endswith(".edu") or domain.endswith(".ac.in"):
        return SourcePolicy(2, 0.82, False)
    return DEFAULT_POLICY
