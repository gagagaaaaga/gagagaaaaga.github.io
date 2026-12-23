"""Opening web pages: turns a link into plain text we can quote from and check against.

The text this file returns is the "ground truth" for the whole agent. Quotes are looked up
in it, so a citation can only point at words that really were on the page.
"""
from __future__ import annotations

import io
import ipaddress
import logging
import re
import socket
import unicodedata
from dataclasses import dataclass
from urllib.parse import quote, urljoin, urlparse
from urllib.request import getproxies

import requests
from bs4 import BeautifulSoup
from bs4.element import PreformattedString
from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)  # it prints a warning for every unusual font

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ResearchBuddy/1.0; personal research tool)",
    "Accept": "text/html,application/xhtml+xml,application/pdf,text/plain;q=0.9,*/*;q=0.5",
    "Accept-Language": "en",
}
MAX_BYTES = 15_000_000
MAX_REDIRECTS = 5
PUBMED = re.compile(r"https?://(?:pubmed\.ncbi\.nlm\.nih\.gov|www\.ncbi\.nlm\.nih\.gov/pubmed)/(\d+)/?(?:[?#].*)?$")
PUBMED_TEXT = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={}&rettype=abstract&retmode=text"
MIN_TEXT = 400  # characters; less than this is usually a cookie wall or an error page
NOT_CONTENT = ["script", "style", "noscript", "template", "title", "svg", "iframe", "form", "button", "nav", "footer"]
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


def check_public(url: str) -> None:
    """Refuse anything that isn't an ordinary public website.

    Links come from the internet, so without this a page could point the agent at your
    router or another device on your home network.
    """
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise PageError("not a web link")
    try:
        found = {info[4][0] for info in socket.getaddrinfo(parts.hostname, None)}
    except (socket.gaierror, UnicodeError):
        if getproxies().get(parts.scheme):
            return  # behind a proxy, and the proxy looks names up for us
        raise PageError("could not find that website") from None
    if any(not ipaddress.ip_address(address.split("%")[0]).is_global for address in found):
        raise PageError("points to a private network address")


def download(url: str) -> tuple[str, str, str | None, bytes]:
    """Follow redirects one at a time, checking each stop. Returns (final url, type, charset, body)."""
    for _ in range(MAX_REDIRECTS + 1):
        check_public(url)
        with requests.get(url, headers=HEADERS, timeout=(10, 25), stream=True, allow_redirects=False) as reply:
            if reply.is_redirect:
                url = urljoin(url, reply.headers["Location"])
                continue
            if reply.status_code != 200:
                raise PageError(f"the site answered with error {reply.status_code}")
            body = bytearray()
            for piece in reply.iter_content(65536):
                body += piece
                if len(body) > MAX_BYTES:
                    raise PageError("file is too large")
            header = reply.headers.get("Content-Type", "").lower()
            charset = re.search(r"charset=[\"']?([\w-]+)", header)
            return url, header.split(";")[0].strip(), charset and charset[1], bytes(body)
    raise PageError("too many redirects")


def tidy(text: str) -> str:
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def html_to_text(html: bytes | str, charset: str | None = None) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser", from_encoding=charset if isinstance(html, bytes) else None)
    title = tidy(soup.title.get_text()) if soup.title else ""
    for tag in soup(NOT_CONTENT):
        tag.decompose()
    for hidden in soup.find_all(string=lambda text: isinstance(text, PreformattedString)):
        hidden.extract()  # comments and other markup a reader never sees
    for words in soup.find_all(string=re.compile("\n")):  # line breaks in the source mean nothing in HTML
        if not words.find_parent("pre"):
            words.replace_with(re.sub(r"\s+", " ", words))
    for tag in soup.find_all(BLOCKS):
        tag.insert_before("\n")
        tag.append("\n")
    return title.replace("\n", " "), tidy(soup.get_text())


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


def open_page(url: str) -> Page:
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
            title, text = html_to_text(body, charset)
        else:
            raise PageError(f"can't read this kind of file ({kind})")
    except PageError:
        raise
    except requests.RequestException as error:
        raise PageError(f"could not connect ({type(error).__name__})") from error
    except Exception as error:  # damaged PDFs and pages fail in many different ways
        raise PageError(f"could not read the file ({type(error).__name__})") from error
    if len(text) < MIN_TEXT:
        raise PageError("no readable text (it may need a login or block automated readers)")
    return Page(tidy_link(url, final), title, text, is_pdf)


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
