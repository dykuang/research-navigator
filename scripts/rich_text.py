"""Shared offline MathML/Markdown presentation assets. Never mutates research data."""
from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path

from rn_core import ResearchError

VENDOR = Path(__file__).resolve().parents[1] / "vendor"
# Official KaTeX 0.16.22 distribution SRI, see https://katex.org/docs/browser.html
KATEX_SRI = "cMkvdD8LoxVzGF/RPUKAcvmm49FQ0oxwDF3BGKtDXcEc+T1b2N+teh/OJfpU0jr6"
CSS = """
.rn-math{display:inline-block;max-width:100%;vertical-align:baseline}
.rn-display{display:block;overflow-x:auto;overflow-y:hidden;padding:.35em 0;text-align:center}
.rn-math-error{white-space:pre-wrap;overflow-wrap:anywhere}
.rn-prose-line{margin:.35em 0;min-width:0;overflow-wrap:anywhere;white-space:pre-wrap}
.rn-md-table{display:block;overflow-x:auto;border-collapse:collapse;max-width:100%}
.rn-md-table th,.rn-md-table td{border:1px solid #ccd7df;padding:.35em .55em;text-align:left}
.rn-code{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf2f6;padding:.1em .25em;border-radius:3px}
.node .heading .rn-math{max-width:100%;overflow:hidden;vertical-align:middle}
#inspector .rn-prose-line{font-size:12px}
.rn-inspector-prose{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;padding:8px;background:#f4f7fb;border-radius:7px}
"""

def _hash(raw,algorithm):
    return base64.b64encode(hashlib.new(algorithm,raw).digest()).decode("ascii")


@lru_cache(maxsize=1)
def assets():
    raw=(VENDOR/"katex"/"katex.min.js").read_bytes()
    if _hash(raw,"sha384")!=KATEX_SRI:
        raise ResearchError("Bundled KaTeX integrity check failed; restore the pinned distribution")
    scripts=[raw.decode("utf-8"),(VENDOR/"rn-rich-text.js").read_text(encoding="utf-8")]
    # HTML parser normalizes CRLF. Hash exactly the text that will execute.
    scripts=[s.replace("\r\n","\n").replace("\r","\n") for s in scripts]
    if any("</script" in s.lower() for s in scripts):
        raise ResearchError("Unsafe renderer script embedding")
    return tuple(scripts)


def renderer_revision():
    """Presentation-only fingerprint; causes old offline canvases to regenerate."""
    return hashlib.sha256(("\n".join(assets())+CSS).encode("utf-8")).hexdigest()


def inject(page,*,nonce=None,hashed_csp=False):
    if nonce is not None and (not nonce or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-" for c in nonce)):
        raise ResearchError("Invalid renderer nonce")
    if "</head>" not in page:
        raise ResearchError("Missing HTML head for rich text renderer")
    scripts=assets()
    if hashed_csp:
        # Existing standalone snapshots have strict CSP and no other JS.
        marker="default-src 'none'; style-src"
        if page.count(marker)!=1:
            raise ResearchError("Missing or ambiguous standalone CSP")
        allowed=" ".join("'sha256-"+_hash(s.encode("utf-8"),"sha256")+"'" for s in scripts)
        page=page.replace(marker,"default-src 'none'; script-src "+allowed+"; style-src",1)
    attr=' nonce="'+nonce+'"' if nonce is not None else ""
    markup="<style>"+CSS+"</style>"+''.join('<script'+attr+'>'+s+'</script>' for s in scripts)
    return page.replace("</head>",markup+"</head>",1)


def svg_label(value,limit=23):
    """Plain SVG label with whole-formula placeholder; full text in SVG title."""
    import re
    text=str(value)
    # Plain SVG must never display a partial TeX expression. If it contains
    # a plausible delimiter, shorten the literal prefix and mark the formula.
    m=re.search(r"(?<!\\)(?:\$\$|\$(?=[^\n$]+\$)|\\\(|\\\[)",text)
    if m:
        text=text[:m.start()].rstrip()+" 〔公式〕"
    return text if len(text)<=limit else text[:limit-1]+"…"
