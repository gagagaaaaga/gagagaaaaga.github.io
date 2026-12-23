"""Opening web pages: turns a link into plain text we can quote from and check against.

The text this file returns is the "ground truth" for the whole agent. Quotes are looked up
in it, so a citation can only point at words that really were on the page.
"""
from __future__ import annotations

import io
import ipaddress
import json
import logging
import os
import re
import socket
import subprocess
import sys
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse
from urllib.request import getproxies

import requests
from bs4 import BeautifulSoup
from bs4.element import PreformattedString, Tag
from pypdf import PdfReader
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

logging.getLogger("pypdf").setLevel(logging.ERROR)  # it prints a warning for every unusual font

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ResearchBuddy/1.0; personal research tool)",
    "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain;q=0.9,*/*;q=0.5",
    "Accept-Language": "en",
}
MAX_BYTES = 15_000_000
MAX_HTML = 3_000_000
MAX_TEXT = 300_000  # characters kept from one page
TIME_LIMIT = 60  # seconds to download and read one page, start to finish
MAX_REDIRECTS = 5
PUBMED = re.compile(r"https?://(?:pubmed\.ncbi\.nlm\.nih\.gov|www\.ncbi\.nlm\.nih\.gov/pubmed)/(\d+)/?(?:[?#].*)?$")
PUBMED_TEXT = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={}&rettype=abstract&retmode=text"
MIN_TEXT = 400  # characters; less than this is usually a cookie wall or an error page
NOT_CONTENT = ["script", "style", "noscript", "template", "title", "svg", "iframe", "form", "button", "nav", "footer"]
HIDDEN = re.compile(r"display:none|visibility:hidden|(?:opacity|font-size):0(?:\.0+)?(?![\d.])")
BLOCKS = ["p", "div", "section", "article", "main", "header", "aside", "li", "ul", "ol", "dl", "dt", "dd",
          "table", "tr", "td", "th", "caption", "figcaption", "blockquote", "pre", "br", "hr",
          "h1", "h2", "h3", "h4", "h5", "h6"]


class PageError(Exception):
    """The page could not be opened or had no readable text."""


@dataclass
class Page:
    url: str
    title: str
    text: str
    is_pdf: bool = False


def public_addresses(name: str) -> list[str]:
    """Look a website's name up, and refuse it if any answer isn't on the public internet."""
    found = list(dict.fromkeys(info[4][0] for info in socket.getaddrinfo(name, None, type=socket.SOCK_STREAM)))
    for address in found:
        number = ipaddress.ip_address(address.split("%")[0])
        number = getattr(number, "ipv4_mapped", None) or number
        if not number.is_global or number.is_multicast:
            raise PageError("points to a private network address")
    return found


def check_public(url: str) -> None:
    """Refuse anything that isn't an ordinary public website.

    Links come from the internet, so without this a page could point the agent at your
    router or another device on your home network.
    """
    if re.search(r"[\\\s\x00-\x1f\x7f]", url):
        raise PageError("not a web link")  # programs disagree on which site such a link means
    try:
        parts = urlparse(url)
        usable = parts.scheme in ("http", "https") and parts.hostname and "@" not in parts.netloc
    except ValueError:
        usable = False
    if not usable:
        raise PageError("not a web link")
    try:
        public_addresses(parts.hostname)
    except (socket.gaierror, UnicodeError):
        if getproxies().get(parts.scheme):
            return  # behind a proxy, and the proxy looks names up for us
        raise PageError("could not find that website") from None


class PublicOnly:
    """Connects only to an address that was just checked, so a name can't change its answer after the check."""

    def _new_conn(self):
        name = self._dns_host
        try:
            addresses = public_addresses(name)
            for address in addresses:
                self._dns_host = address  # the site's name is still what its certificate is checked against
                try:
                    return super()._new_conn()
                except (ConnectTimeoutError, NewConnectionError):
                    if address == addresses[-1]:
                        raise
        except (socket.gaierror, UnicodeError):
            raise PageError("could not find that website") from None
        finally:
            self._dns_host = name


class PublicHTTP(PublicOnly, HTTPConnection):
    pass


class PublicHTTPS(PublicOnly, HTTPSConnection):
    pass


class PublicHTTPPool(HTTPConnectionPool):
    ConnectionCls = PublicHTTP


class PublicHTTPSPool(HTTPSConnectionPool):
    ConnectionCls = PublicHTTPS


class PublicAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs) -> None:
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"http": PublicHTTPPool, "https": PublicHTTPSPool}


def download(url: str) -> tuple[str, str, str | None, bytes]:
    """Follow redirects one at a time, checking each stop. Returns (final url, type, charset, body)."""
    with requests.Session() as session:
        for scheme in ("http://", "https://"):
            session.mount(scheme, PublicAdapter())
        for _ in range(MAX_REDIRECTS + 1):
            check_public(url)
            with session.get(url, headers=HEADERS, timeout=(10, 25), stream=True, allow_redirects=False) as reply:
                if reply.is_redirect:
                    url = urljoin(url, reply.headers["Location"])
                    continue
                if reply.status_code != 200:
                    raise PageError(f"the site answered with error {reply.status_code}")
                header = reply.headers.get("Content-Type", "").lower()
                body = bytearray()
                for piece in reply.iter_content(65536):
                    body += piece
                    if len(body) > (MAX_HTML if "html" in header else MAX_BYTES):
                        raise PageError("file is too large")
                charset = re.search(r"charset=[\"']?([\w-]+)", header)
                return url, header.split(";")[0].strip(), charset and charset[1], bytes(body)
    raise PageError("too many redirects")


def tidy(text: str) -> str:
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def is_hidden(tag: Tag) -> bool:
    """Whether the page marks this part as not shown. Hiding done in a separate style sheet can't be seen from here."""
    if tag.name in ("html", "body"):
        return False  # some sites hide the whole page for a moment while it loads
    return tag.has_attr("hidden") or bool(HIDDEN.search(re.sub(r"\s+", "", str(tag.get("style", ""))).lower()))


def html_to_text(html: bytes | str, charset: str | None = None) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser", from_encoding=charset if isinstance(html, bytes) else None)
    title = tidy(soup.title.get_text()) if soup.title else ""
    parts: list[str] = []
    waiting = [(soup, False)]  # what is still to be read, next item last; the flag means "inside <pre>"
    while waiting:
        node, as_typed = waiting.pop()
        if isinstance(node, Tag):
            if node.name in NOT_CONTENT or is_hidden(node):
                continue
            if node.name in BLOCKS:
                parts.append("\n")
                waiting.append(("\n", True))
            waiting += [(child, as_typed or node.name == "pre") for child in reversed(node.contents)]
        elif not isinstance(node, PreformattedString):  # comments and other markup a reader never sees
            parts.append(node if as_typed else re.sub(r"\s+", " ", node))  # line breaks in the source mean nothing in HTML
    return title.replace("\n", " "), tidy("".join(parts))


def pdf_to_text(body: bytes) -> tuple[str, str]:
    reader = PdfReader(io.BytesIO(body))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # rejoin words split across lines
    title = (reader.metadata.title if reader.metadata else None) or ""
    return str(title).strip(), tidy(text)


def tidy_link(asked: str, final: str) -> str:
    """The cleanest address for a page: without the login or cookie notes some sites add while redirecting."""
    a, b = urlparse(asked), urlparse(final)
    if (a.hostname, a.path.rstrip("/")) == (b.hostname, b.path.rstrip("/")):
        return asked
    default = {"http": 80, "https": 443}.get(b.scheme)
    return b._replace(netloc=b.netloc.removesuffix(f":{default}")).geturl()


def open_pubmed(url: str, number: str) -> Page:
    """PubMed's pages turn programs away, but its official service for programs gives the same abstract."""
    _, _, _, body = download(PUBMED_TEXT.format(number))
    paragraphs = [" ".join(part.split()) for part in re.split(r"\n\s*\n", body.decode("utf-8", "replace"))]
    text = "\n".join(part for part in paragraphs if part)
    if len(text) < MIN_TEXT:
        raise PageError("PubMed has no abstract for this paper")
    return Page(url, paragraphs[1] if len(paragraphs) > 1 else "", text)


def read_page(url: str) -> Page:
    """Download a link and return its readable text, or raise PageError saying why not."""
    try:
        pubmed = PUBMED.match(url)
        if pubmed:
            return open_pubmed(url, pubmed[1])
        final, kind, charset, body = download(url)
        is_pdf = kind == "application/pdf" or body[:5] == b"%PDF-"
        if is_pdf:
            title, text = pdf_to_text(body)
        elif kind in ("text/html", "application/xhtml+xml", "text/plain", ""):
            if len(body) > MAX_HTML:
                raise PageError("file is too large")
            title, text = html_to_text(body, charset)
        else:
            raise PageError("can't read this kind of file")
    except PageError:
        raise
    except requests.RequestException as error:
        raise PageError(f"could not connect ({type(error).__name__})") from error
    except Exception as error:  # damaged PDFs and pages fail in many different ways
        raise PageError(f"could not read the file ({type(error).__name__})") from error
    if len(text) < MIN_TEXT:
        raise PageError("no readable text (it may need a login or block automated readers)")
    return Page(tidy_link(url, final), title[:300], text[:MAX_TEXT], is_pdf)


def open_page(url: str) -> Page:
    """read_page in a separate Python process, which is stopped if it takes too long.

    A slow website or a page built to be hard to read can then only cost its own time limit.
    """
    quiet = {key: value for key, value in os.environ.items() if not key.startswith("ANTHROPIC_")}  # it needs no key
    try:
        done = subprocess.run([sys.executable, "-m", "buddy.web"], input=json.dumps(url).encode(), capture_output=True,
                              cwd=Path(__file__).resolve().parent.parent, env=quiet, timeout=TIME_LIMIT)
    except subprocess.TimeoutExpired:
        raise PageError("took too long to read") from None
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        raise PageError("could not read the file") from None
    if "problem" in answer:
        raise PageError(answer["problem"])
    return Page(**answer)


# --- Finding a quote inside a page ------------------------------------------------------

SAME = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201b": "'", "\u201c": '"', "\u201d": '"',
                      "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
                      "\u00ad": None, "\u200b": None, "\ufeff": None})


def simplify(text: str) -> tuple[str, list[int]]:
    """Lowercase, straighten curly quotes and drop spaces, remembering where each character came from.

    Only looks change here, never words or numbers, so "5%" can't be matched to "50%".
    """
    letters, origin = [], []
    for position, char in enumerate(text):
        for plain in unicodedata.normalize("NFKC", char).translate(SAME).lower():
            if not plain.isspace():
                letters.append(plain)
                origin.append(position)
    return "".join(letters), origin


def find_quote(quoted: str, text: str) -> tuple[int, int] | None:
    """Where the quote sits in the page text, as (start, end), or None if it isn't there."""
    needle, _ = simplify(quoted.strip().strip('"\u201c\u201d'))
    if len(needle) < 15:
        return None  # too short to prove anything
    haystack, origin = simplify(text)
    at = haystack.find(needle)
    while at >= 0:
        start, end = origin[at], origin[at + len(needle) - 1] + 1
        # Reject a match that begins or ends in the middle of a word or number ("5 people" in "15 people").
        cut_start = start > 0 and text[start].isalnum() and text[start - 1].isalnum()
        cut_end = end < len(text) and text[end - 1].isalnum() and text[end].isalnum()
        decimal_start = start > 1 and text[start].isdigit() and text[start - 1] in ".," and text[start - 2].isdigit()
        decimal_end = end + 1 < len(text) and text[end - 1].isdigit() and text[end] in ".," and text[end + 1].isdigit()
        if not (cut_start or cut_end or decimal_start or decimal_end):
            return start, end
        at = haystack.find(needle, at + 1)
    return None


def link_to_quote(url: str, quoted: str, is_pdf: bool) -> str:
    """A link that makes the browser scroll to the quote and highlight it (web pages only)."""
    if is_pdf:
        return url
    words = quoted.split("\n")[0].split()
    part = lambda some: quote(" ".join(some), safe="").replace("-", "%2D")
    target = part(words) if len(words) <= 10 else f"{part(words[:5])},{part(words[-5:])}"
    return f"{url.split('#')[0]}#:~:text={target}"


if __name__ == "__main__":  # the separate process started by open_page
    try:
        answer = asdict(read_page(json.loads(sys.stdin.buffer.read())))
    except PageError as problem:
        answer = {"problem": str(problem)}
    sys.stdout.write(json.dumps(answer))  # plain ASCII, so it reads the same on every computer
