from __future__ import annotations

import ipaddress
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.core.config import settings
from app.core.errors import AppError, ValidationAppError

_ALLOWED_PORTS = {80, 443}
_HTML_TYPES = ("text/html", "application/xhtml+xml")
_ROBOTS_AGENT = "ProspectOSBot"
_ROBOTS_MAX_BYTES = 512 * 1024


@dataclass
class FetchedPage:
    url: str
    final_url: str
    status_code: int
    content_type: str
    text: str
    truncated: bool


def normalise_url(raw: str) -> str:
    """Return an absolute http(s) URL, adding https:// when the scheme is missing."""
    value = (raw or "").strip()
    if not value:
        raise ValidationAppError("Enter a website address", code="invalid_url")
    if "://" not in value:
        value = "https://" + value
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValidationAppError("Only http and https addresses are supported", code="invalid_url")
    if parts.username or parts.password:
        raise ValidationAppError("Addresses with credentials are not allowed", code="invalid_url")
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, ""))


def _is_blocked(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"))
    )


def resolve_public_address(host: str, port: int) -> str:
    """Resolve a host and return one address, refusing any host that resolves to a non-public address."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValidationAppError("That website address could not be found", code="url_unresolvable") from exc
    addresses = [info[4][0] for info in infos]
    if not addresses:
        raise ValidationAppError("That website address could not be found", code="url_unresolvable")
    if not settings.allow_private_network_fetch and any(_is_blocked(a) for a in addresses):
        raise ValidationAppError("That address is not allowed", code="url_blocked")
    return addresses[0]


def _get(
    url: str,
    *,
    accept: Callable[[str], bool],
    not_a_page_message: str,
    check_robots: bool,
    raise_for_status: bool = True,
    max_bytes: int | None = None,
) -> FetchedPage:
    """One safe GET, following redirects by hand.

    Every hop (the first request and each redirect) is checked: scheme, port, and that the host resolves only to
    public addresses. The request is then made to the checked IP address, so a second DNS answer cannot point it
    somewhere else; TLS still validates the certificate against the original host name. The body is read in chunks
    and cut off at the byte limit.
    """
    current = normalise_url(url)
    for _hop in range(settings.website_fetch_max_redirects + 1):
        parts = urlsplit(current)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if port not in _ALLOWED_PORTS:
            raise ValidationAppError("That port is not allowed", code="url_blocked")
        ip = resolve_public_address(host, port)
        if check_robots:
            ensure_robots_allows(current)
        ip_host = f"[{ip}]" if ":" in ip else ip
        target = urlunsplit((parts.scheme, f"{ip_host}:{port}", parts.path or "/", parts.query, ""))
        headers = {
            "Host": parts.netloc,
            "User-Agent": settings.fetch_user_agent,
            "Accept": "text/html,application/xhtml+xml,text/plain",
        }
        extensions = {"sni_hostname": host} if parts.scheme == "https" else {}
        try:
            with httpx.Client(timeout=settings.website_fetch_timeout, follow_redirects=False) as client:
                with client.stream("GET", target, headers=headers, extensions=extensions) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get("location")
                        if not location:
                            raise ValidationAppError("The website redirected without a destination", code="fetch_failed")
                        current = normalise_url(urljoin(current, location))
                        continue
                    content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
                    if response.status_code >= 400:
                        if raise_for_status:
                            raise ValidationAppError(
                                f"The website answered with status {response.status_code}", code="fetch_failed"
                            )
                        return FetchedPage(url=url, final_url=current, status_code=response.status_code,
                                           content_type=content_type, text="", truncated=False)
                    if not accept(content_type):
                        raise ValidationAppError(not_a_page_message, code="not_html")
                    limit = max_bytes or settings.website_fetch_max_bytes
                    chunks: list[bytes] = []
                    size = 0
                    truncated = False
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > limit:
                            chunks.append(chunk[: len(chunk) - (size - limit)])
                            truncated = True
                            break
                        chunks.append(chunk)
                    encoding = response.encoding or "utf-8"
                    text = b"".join(chunks).decode(encoding, errors="replace")
                    return FetchedPage(url=url, final_url=current, status_code=response.status_code,
                                       content_type=content_type, text=text, truncated=truncated)
        except httpx.HTTPError as exc:
            raise ValidationAppError("The website could not be reached", code="fetch_failed") from exc
    raise ValidationAppError("The website redirected too many times", code="fetch_failed")


def fetch_page(url: str) -> FetchedPage:
    """Fetch one HTML page, if the site's robots.txt allows it."""
    return _get(url, accept=lambda t: t in _HTML_TYPES, not_a_page_message="That address did not return a web page",
                check_robots=True)


# ---- robots.txt -------------------------------------------------------------------------------------------------

# origin -> (expires_at, parser). A parser of None means "everything is disallowed" (the file could not be read).
_robots_cache: dict[str, tuple[float, RobotFileParser | None]] = {}


def fetch_robots_text(origin: str) -> tuple[int, str]:
    """Return (status, body) for the origin's robots.txt. Raises AppError when the site cannot be reached."""
    page = _get(
        origin + "/robots.txt",
        accept=lambda t: t == "" or t.startswith("text/"),
        not_a_page_message="robots.txt was not a text file",
        check_robots=False,
        raise_for_status=False,
        max_bytes=_ROBOTS_MAX_BYTES,
    )
    return page.status_code, page.text


def _policy(origin: str) -> RobotFileParser | None:
    cached = _robots_cache.get(origin)
    now = time.monotonic()
    if cached and cached[0] > now:
        return cached[1]
    parser: RobotFileParser | None
    try:
        status, body = fetch_robots_text(origin)
    except AppError:
        parser = None  # unreachable: RFC 9309 says to assume access is not allowed
    else:
        if 200 <= status < 300:
            parser = RobotFileParser()
            parser.parse(body.splitlines())
        elif 400 <= status < 500:
            parser = RobotFileParser()  # no robots.txt: everything is allowed
            parser.parse([])
        else:
            parser = None  # server error: assume access is not allowed
    if len(_robots_cache) > 500:
        _robots_cache.clear()
    _robots_cache[origin] = (now + settings.robots_cache_seconds, parser)
    return parser


def ensure_robots_allows(url: str) -> None:
    """Refuse a page the site's robots.txt does not allow ProspectOS to fetch."""
    if not settings.respect_robots_txt:
        return
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    parser = _policy(origin)
    if parser is None:
        raise ValidationAppError(
            "Could not confirm that this website's robots.txt allows automated access, so it was not read",
            code="robots_unconfirmed",
        )
    if not parser.can_fetch(_ROBOTS_AGENT, url):
        raise ValidationAppError(
            "This website's robots.txt does not allow automated access to that page, so it was not read. "
            "You can add the information yourself.",
            code="robots_disallowed",
        )
