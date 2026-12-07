"""fetch_url, the web tool JobPortal runs itself for the AI: it reads one public web page and hands its text to the model.

How it fits: ai/client.py offers fetch_url on web tasks (AI hunts, application packages) and sends each call the model makes
to fetch_public() here. The URL comes from the model, and the model may have read it on a hostile page, so this module is
a security boundary. It moved out of client.py so it can be read and tested on its own.

Key ideas:
- Only http(s) pages on the public internet. A page (or a confused model) can't make JobPortal read its own API on
  127.0.0.1, the user's router or anything else on their network.
- Each host name is looked up once, every address it resolves to must be public, and the request connects to that checked
  address (DNS rebinding can't swap in a private one in between). Redirects are followed by hand so every hop is checked.
- Every outcome is text for the model, never an exception: a refusal or a failure becomes a short explanation.
- A page is cut to FETCH_LIMIT characters of readable text, and the download stops at MAX_PAGE_BYTES."""
import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx

from jobportal.core.textutil import html_to_text

UA = "Mozilla/5.0 (compatible; JobPortal; +https://github.com/mattsaund/JobPortal)"  # the User-Agent fetch_url sends
FETCH_LIMIT = 12000  # characters of page text that fetch_url hands the model
MAX_PAGE_BYTES = 5_000_000  # fetch_url stops downloading a page after this many bytes
MAX_REDIRECTS = 5


async def fetch_public(url: str) -> str:
    """The readable text of a public web page. This is the reply the model gets for each fetch_url call.

    It always returns text and never raises, because the URL comes from the model: a refusal or a failure becomes a
    short explanation the model can act on. Only http(s) addresses on the public internet are fetched, so a web page
    (or a confused model) can't make JobPortal read its own API on 127.0.0.1 or anything else on the user's network.
    Redirects are followed by hand, so every hop passes the same check. HTML is turned into plain text, and the text is
    cut to FETCH_LIMIT characters. Network call."""
    headers = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    # No pooled connections: each request connects to its own checked address (see _check_url), so a connection opened for
    # one host name must never be reused for another one on the same address.
    async with httpx.AsyncClient(timeout=25, headers=headers, limits=httpx.Limits(max_keepalive_connections=0)) as client:
        for _ in range(MAX_REDIRECTS + 1):
            refusal, target = await _check_url(url)
            if refusal:
                return refusal
            try:
                async with client.stream("GET", target["url"], headers={"Host": target["host"]}, follow_redirects=False,
                                         extensions={"sni_hostname": target["sni"]}) as response:
                    location = response.headers.get("location")
                    if response.is_redirect and location:
                        url = urljoin(url, location)
                        continue
                    return await _page_text(response, url)
            except Exception as e:  # noqa: BLE001 (any failure must become a reply the model can read, never a crash)
                return f"Couldn't fetch {url}: {type(e).__name__}"
    return "Too many redirects."


async def _check_url(url: str) -> tuple[str, dict]:
    """Decide whether fetch_url may fetch `url`. Returns (why not, {}) for a refusal, or ("", target) where target says how
    to connect: "url" is the address with the host name swapped for the checked IP, "host" is the Host header to send,
    and "sni" is the name TLS presents and checks the certificate against.

    Connecting to the IP that passed the check closes a gap: if httpx looked the name up again, a hostile DNS server could
    answer with a public address for the check and a private one for the connection (DNS rebinding)."""
    try:
        parts = urlparse(url or "")
        port = parts.port  # raises ValueError when the port isn't a number from 0 to 65535
    except ValueError:
        return "That isn't a valid URL.", {}
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "Only public http(s) pages can be fetched.", {}
    ip = await _public_address(parts.hostname)
    if not ip:
        return "That address isn't on the public internet, so it can't be fetched.", {}
    host = parts.hostname + (f":{port}" if port else "")
    ip_host = f"[{ip}]" if ":" in ip else ip  # IPv6 addresses go in brackets inside a URL
    pinned = parts._replace(netloc=ip_host + (f":{port}" if port else "")).geturl()
    return "", {"url": pinned, "host": host, "sni": parts.hostname}


async def _public_address(host: str) -> str | None:
    """One address to connect to for `host`, or None unless every address it resolves to is on the public internet.
    Names that don't resolve, and loopback, private, link-local and other special addresses, are not public."""
    try:
        # getaddrinfo blocks, so it runs in a worker thread. It raises ValueError (UnicodeError) for names that can't be
        # encoded, such as one with a label longer than 63 characters.
        infos = await asyncio.to_thread(socket.getaddrinfo, host, None)
    except (OSError, ValueError):
        return None
    # split("%") drops an IPv6 zone id such as "%eth0" before the address is parsed.
    addresses = [info[4][0].split("%")[0] for info in infos]
    if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses):
        return None
    return addresses[0]


async def _page_text(response: httpx.Response, url: str) -> str:
    """fetch_url's reply for a page that didn't redirect: "HTTP <status> <url>", a blank line, then the page text."""
    ctype = response.headers.get("content-type", "")
    is_html = "html" in ctype
    if not (is_html or ctype.startswith("text/") or "json" in ctype or "xml" in ctype):
        return f"HTTP {response.status_code} {url}: not a text page ({ctype or 'unknown type'})."
    # Read the body in chunks and stop at MAX_PAGE_BYTES, so a huge page can't fill memory.
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body += chunk
        if len(body) >= MAX_PAGE_BYTES:
            break
    text = body.decode(response.encoding or "utf-8", errors="replace")
    if is_html:
        text = html_to_text(text)
    return f"HTTP {response.status_code} {url}\n\n{text[:FETCH_LIMIT]}"
