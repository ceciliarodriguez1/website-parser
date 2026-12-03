"""Download one web page from a URL, with safety checks."""

import ipaddress
import socket
import time
from dataclasses import dataclass

import httpx

MAX_BYTES = 5 * 1024 * 1024
MAX_URL_CHARS = 2000
MAX_REDIRECTS = 5
DOWNLOAD_SECONDS = 30
REDIRECT_CODES = (301, 302, 303, 307, 308)
HTML_TYPES = ("text/html", "application/xhtml+xml")
HEADERS = {
    # A general name. The program sends no personal data to the website.
    "User-Agent": "Mozilla/5.0 (compatible; website-parser/0.1)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en",
}


class LoadError(Exception):
    pass


@dataclass
class LoadedPage:
    data: bytes
    source: str  # the URL that the user gave
    charset: str | None = None


def load(value: str, allow_http: bool = False) -> LoadedPage:
    url = value.strip()
    if not url.lower().startswith(("http://", "https://")):
        raise LoadError("The input is not a URL. A URL starts with http:// or https://.")
    if len(url) > MAX_URL_CHARS:
        raise LoadError(f"The URL is longer than {MAX_URL_CHARS} characters.")
    data, charset = _download(url, allow_http=allow_http)
    if not data.strip():
        raise LoadError("The page is empty.")
    return LoadedPage(data=data, source=url, charset=charset)


def _public_address(host: str, port: int) -> str:
    """Find the network address of the host. Refuse an address that is not public.

    This blocks URLs that point at this computer or at a private network.
    """
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as error:
        raise LoadError(f"Cannot find the address of {host}.") from error
    addresses = [ipaddress.ip_address(item[4][0].split("%")[0]) for item in found]
    if not addresses:
        raise LoadError(f"Cannot find the address of {host}.")
    for address in addresses:
        real = getattr(address, "ipv4_mapped", None) or address
        if not real.is_global:
            raise LoadError(
                f"Refused: {host} points at a private or local address ({address})."
            )
    return str(addresses[0])


def _check_scheme(current: httpx.URL, previous: str | None, allow_http: bool) -> None:
    """Refuse a URL that has no encryption.

    An http URL has no encryption. A person on the same network can read
    and change the page. So the program needs https, unless the user
    permits http. A redirect from https to http is always refused.
    """
    if current.scheme not in ("http", "https") or not current.host:
        raise LoadError(f"Refused: the URL {current} is not an http or https URL.")
    if current.scheme == "https":
        return
    if previous == "https":
        raise LoadError(
            f"Refused: the website redirects from https to http ({current}). "
            "An http URL has no encryption."
        )
    if not allow_http:
        raise LoadError(
            f"Refused: the URL {current} is an http URL, which has no encryption. "
            "Use the https URL. To use the http URL anyway, add --allow-http."
        )


def _download(
    url: str, transport: httpx.BaseTransport | None = None, allow_http: bool = False
) -> tuple[bytes, str | None]:
    """Download the URL. Check each redirect, and connect only to a checked address.

    The program finds the address of the host one time, checks it, and then
    connects to that same address. So the host cannot give a public address
    for the check and a private address for the connection (DNS rebinding).
    """
    try:
        current = httpx.URL(url)
        with httpx.Client(
            transport=transport, follow_redirects=False, timeout=DOWNLOAD_SECONDS
        ) as client:
            previous = None
            for _ in range(MAX_REDIRECTS + 1):
                _check_scheme(current, previous, allow_http)
                previous = current.scheme
                if current.userinfo:
                    raise LoadError("Refused: the URL contains a user name or a password.")
                port = current.port or (443 if current.scheme == "https" else 80)
                address = _public_address(current.host, port)
                extensions = {"sni_hostname": current.host} if current.scheme == "https" else {}
                request = client.build_request(
                    "GET",
                    current.copy_with(host=address),
                    headers={**HEADERS, "Host": current.netloc.decode("ascii")},
                    extensions=extensions,
                )
                response = client.send(request, stream=True)
                try:
                    if response.status_code in REDIRECT_CODES and "location" in response.headers:
                        current = current.join(response.headers["location"])
                        continue
                    _check_status(response.status_code)
                    _check_type(response.headers.get("content-type", ""))
                    return _read_body(response), response.charset_encoding
                finally:
                    response.close()
            raise LoadError("The URL has too many redirects.")
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        raise LoadError(f"Download failed: {error}") from error


def _check_status(status: int) -> None:
    if status in (401, 403):
        raise LoadError(
            f"The website refused the request (status {status}). "
            "The page possibly needs a login, or the website blocks programs."
        )
    if status == 404:
        raise LoadError("The website did not find the page (status 404).")
    if status == 429:
        raise LoadError("The website got too many requests (status 429). Try again later.")
    if status >= 400:
        raise LoadError(f"The website gave an error (status {status}).")
    if status != 200:
        raise LoadError(f"The website gave no page (status {status}).")


def _check_type(content_type: str) -> None:
    kind = content_type.split(";")[0].strip().lower()
    if kind not in HTML_TYPES:
        raise LoadError(
            f"Refused: the URL does not give a web page (content type: {kind or 'none'}). "
            "For a PDF, use pdf-parser."
        )


def _read_body(response: httpx.Response) -> bytes:
    # The limit applies to the data after decompression.
    chunks: list[bytes] = []
    size = 0
    deadline = time.monotonic() + DOWNLOAD_SECONDS
    for chunk in response.iter_bytes():
        if time.monotonic() > deadline:
            raise LoadError(f"The download took more than {DOWNLOAD_SECONDS} seconds.")
        size += len(chunk)
        if size > MAX_BYTES:
            raise LoadError("The page is larger than 5 MB.")
        chunks.append(chunk)
    return b"".join(chunks)
