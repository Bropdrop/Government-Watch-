"""Self-contained, source-conscious evidence reports.

Rendering never calls a model or downloads a URL. Values from source documents,
models, and replay files are treated as untrusted text. The engine decides what
passes; this module preserves that decision and its limitations for readers.
"""

from __future__ import annotations

import html
import ipaddress
import json
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit


_CATEGORY_LABELS = {
    "scope_and_definitions": "Scope and definitions",
    "rights_duties_and_permissions": "Rights, duties and permissions",
    "eligibility_and_benefits": "Eligibility and benefits",
    "taxes_fees_and_funding": "Taxes, fees and funding",
    "enforcement_and_penalties": "Enforcement and penalties",
    "government_powers": "Government powers",
    "oversight_appeals_and_review": "Oversight, appeals and review",
    "privacy_and_disclosure": "Privacy and disclosure",
    "commencement_and_transition": "Commencement and transition",
    "other_substantive_change": "Other substantive change",
}
_MODES = {
    "fixture_replay": (
        "Fixture replay",
        "Recorded example responses were replayed. No live model review was performed.",
    ),
    "supplied_review": (
        "Supplied review",
        "User-supplied analyst and auditor responses were checked. This is not a live model run.",
    ),
    "live_model": (
        "Live model review",
        "A model supplied the analysis and review. Its semantic judgments can still be wrong.",
    ),
}
_SOURCE_NOTE = (
    "Source URLs are supplied metadata. This report does not establish that the text "
    "was downloaded from those URLs, is authentic, or states the law currently in force."
)
_SCOPE_NOTE = (
    "Completeness refers to the declared supplied scope and is asserted by the supplier. "
    "Accepted findings compare bill wording; they do not establish legal effects."
)
_BUNDLE_SOURCE_NOTE = (
    "The recorded source bundle was reconstructed from retained Parliament HTML and XML. "
    "Hashes check consistency; they do not authenticate a publisher signature or recorded "
    "retrieval time, or establish the law currently in force."
)
_BUNDLE_SCOPE_NOTE = (
    "Completeness covers the supported XML publication structure; extraction details and "
    "explicit omissions are recorded below. Accepted findings compare bill wording; "
    "they do not establish legal effects."
)
_DIRECTIONAL_CONTROLS = {
    "\u061c": "ARABIC LETTER MARK", "\u200e": "LEFT-TO-RIGHT MARK", "\u200f": "RIGHT-TO-LEFT MARK",
    "\u202a": "LEFT-TO-RIGHT EMBEDDING", "\u202b": "RIGHT-TO-LEFT EMBEDDING",
    "\u202c": "POP DIRECTIONAL FORMATTING", "\u202d": "LEFT-TO-RIGHT OVERRIDE",
    "\u202e": "RIGHT-TO-LEFT OVERRIDE", "\u2066": "LEFT-TO-RIGHT ISOLATE",
    "\u2067": "RIGHT-TO-LEFT ISOLATE", "\u2068": "FIRST STRONG ISOLATE", "\u2069": "POP DIRECTIONAL ISOLATE",
}
_DISPLAY_NOTE = (
    "Directional formatting controls are displayed as visible Unicode code-point labels. "
    "Original quotation strings and offsets remain unchanged in report.json."
)


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _visible_text(value: Any) -> str:
    return "".join(f"⟦U+{ord(char):04X} {_DIRECTIONAL_CONTROLS[char]}⟧"
                   if char in _DIRECTIONAL_CONTROLS else char for char in _text(value))


def _has_directional_controls(value: Any) -> bool:
    pending, seen = [value], set()
    while pending:
        item = pending.pop()
        if isinstance(item, str) and any(char in _DIRECTIONAL_CONTROLS for char in item):
            return True
        if isinstance(item, (Mapping, list, tuple)) and id(item) not in seen:
            seen.add(id(item))
            if isinstance(item, Mapping):
                pending.extend(item.keys())
                pending.extend(item.values())
            else:
                pending.extend(item)
    return False


def _h(value: Any) -> str:
    # Literal CR is normalized by HTML parsers; a character reference preserves
    # it in quoted evidence, including CRLF text, after parsing.
    return html.escape(_visible_text(value), quote=True).replace("\r", "&#13;")


def _md(value: Any) -> str:
    """Escape an untrusted value as one Markdown text line, not Markdown syntax."""
    value = " ".join(_visible_text(value).splitlines())
    value = html.escape(value, quote=False)
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~=-])", r"\\\1", value)


def _fence(value: Any) -> str:
    """Keep exact evidence inside a fence that its contents cannot terminate."""
    value = _visible_text(value)
    longest = max((len(match.group()) for match in re.finditer(r"`+", value)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{value}\n{fence}"


def _safe_https(value: Any) -> str | None:
    """Allow ordinary absolute HTTPS URLs, with no credentials or parser ambiguity."""
    if not isinstance(value, str) or not value or "\\" in value:
        return None
    if any(char in _DIRECTIONAL_CONTROLS for char in value):
        return None
    if any(ord(char) <= 32 or ord(char) == 127 for char in value):
        return None
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.netloc
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            return None
        # Reading .port rejects malformed and out-of-range ports.
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            return None
        hostname = parsed.hostname
        if "%" in hostname:
            return None
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            ascii_host = hostname.encode("idna").decode("ascii").rstrip(".")
            if not ascii_host or len(ascii_host) > 253:
                return None
            if any(
                not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                for label in ascii_host.split(".")
            ):
                return None
    except (ValueError, UnicodeError):
        return None
    return value


def _link_html(value: Any, label: str = "Open supplied source URL") -> str:
    url = _safe_https(value)
    if url is None:
        return '<span class="muted">No safe HTTPS source link supplied.</span>'
    return f'<a href="{_h(url)}" rel="noopener noreferrer">{_h(label)}</a>'


def _link_markdown(value: Any) -> str:
    url = _safe_https(value)
    if url is None:
        return "No safe HTTPS source link supplied."
    # Angle-bracket destinations avoid parenthesis ambiguity; encode their own delimiters.
    destination = url.replace("<", "%3C").replace(">", "%3E")
    return f"[Open supplied source URL](<{destination}>)"


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _number(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return max(0, int(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _status(report: Mapping[str, Any]) -> tuple[str, str, str]:
    status, outcome = report.get("analysis_status"), report.get("outcome")
    if status == "failed" or outcome == "failed":
        return "failed", "Review failed", "The review did not finish successfully. No clean result can be inferred."
    if status == "incomplete":
        return "incomplete", "Review incomplete", "Coverage or review is incomplete. Any findings below cover only the work completed."
    if outcome == "needs_review":
        return "incomplete", "Review needs attention", "Some candidates or coverage questions remain unresolved."
    if outcome == "no_verified_findings":
        return (
            "empty",
            "No findings passed the configured checks",
            "No accepted findings were produced within the supplied scope. This does not establish that the bill is unchanged.",
        )
    if status == "complete" and outcome == "findings":
        return "complete", "Findings ready for review", "The configured review completed for the supplied scope. Read each finding beside its exact evidence."
    return "incomplete", "Review status unavailable", "The report does not establish a completed review."


def _mode(report: Mapping[str, Any]) -> tuple[str, str]:
    return _MODES.get(
        _text(report.get("review_mode")),
        ("Review mode unspecified", "The report does not identify how the semantic review was obtained."),
    )


def _origin(pair: Mapping[str, Any]) -> str:
    return {"synthetic": "Synthetic example", "supplied": "Supplied text"}.get(
        _text(pair.get("origin")), "Source origin unspecified"
    )


def _featured_count(report: Mapping[str, Any], findings: list[Any]) -> int:
    count = _mapping(report.get("counts")).get("displayed", 5)
    return min(5, len(findings), _number(count, 5))


def _reasons(review: Mapping[str, Any]) -> list[str]:
    reasons = [_text(reason) for reason in _items(review.get("reasons"))]
    audit = _mapping(review.get("audit"))
    for name, check in _mapping(audit.get("checks")).items():
        check = _mapping(check)
        if check.get("pass") is not True:
            detail = _text(check.get("reason")) or "The check did not pass."
            reasons.append(f"{_text(name).replace('_', ' ')}: {detail}")
    return list(dict.fromkeys(reason for reason in reasons if reason)) or ["No reason was recorded."]


def _span_note(span: Any) -> str:
    span = _mapping(span)
    if isinstance(span.get("start"), int) and isinstance(span.get("end"), int):
        return f"Source characters {span['start']}–{span['end']} · Unicode code points; end exclusive"
    return "Source offsets not recorded."


def _source_html(side: str, document: Mapping[str, Any]) -> str:
    label = "Earlier version" if side == "old" else "Later version"
    identity = f"Parliament {_text(document.get('parliament'))} · session {_text(document.get('session'))}"
    return (
        f'<article class="source-card"><p class="eyebrow">{label}</p>'
        f'<h3>{_h(document.get("version_label", "Version unspecified"))}</h3>'
        '<dl class="source-meta">'
        f'<div><dt>Published</dt><dd>{_h(document.get("published_at", "Unknown"))}</dd></div>'
        f'<div><dt>Bill</dt><dd>{_h(document.get("bill_number", "Unknown"))}</dd></div>'
        f'<div><dt>Identity</dt><dd>{_h(identity)}</dd></div>'
        f'<div><dt>Language</dt><dd>{_h(document.get("language", "Unknown"))}</dd></div>'
        f'<div><dt>Supplied completeness</dt><dd>{_h(document.get("completeness", "unknown"))}</dd></div>'
        '</dl>'
        f'<p class="source-link">{_link_html(document.get("source_url"))}</p></article>'
    )


def _quote_html(finding: Mapping[str, Any], side: str) -> str:
    quote, clause = finding.get(f"{side}_quote"), finding.get(f"{side}_clause")
    heading = "Before" if side == "old" else "After"
    body = (
        '<p class="no-counterpart">No quoted counterpart supplied.</p>'
        if quote is None
        else f'<pre class="quotation"><code>{_h(quote)}</code></pre>'
    )
    span = _mapping(finding.get("evidence")).get(side)
    note = f'<p class="offset">{_h(_span_note(span))}</p>' if quote is not None else ""
    return (
        f'<section class="quote-pane {side}" aria-label="{heading} evidence">'
        f'<div class="quote-label"><h4>{heading}</h4><span>{_h(clause or "No clause reference")}</span></div>'
        f'{body}{note}</section>'
    )


def _finding_html(finding: Mapping[str, Any], number: int) -> str:
    priority = _text(finding.get("review_priority"))
    priority_class = priority if priority in {"high", "medium", "low"} else "unknown"
    category = _CATEGORY_LABELS.get(_text(finding.get("category")), _text(finding.get("category")))
    contexts = []
    for context in _items(finding.get("context_quotes")):
        context = _mapping(context)
        contexts.append(
            f'<p class="context-label">{_h(context.get("side"))} · {_h(context.get("role"))}</p>'
            f'<pre class="quotation"><code>{_h(context.get("quote"))}</code></pre>'
        )
    context_html = (
        '<details class="context"><summary>Supporting context quotations</summary>'
        + "".join(contexts) + '</details>'
        if contexts else ""
    )
    return (
        f'<article class="finding" id="finding-{number}">'
        f'<div class="finding-top"><span class="finding-number">{number:02d}</span>'
        f'<div class="finding-heading"><p class="eyebrow">{_h(category)} · {_h(finding.get("change_type"))}</p>'
        f'<h3>{_h(finding.get("headline", "Untitled finding"))}</h3></div>'
        f'<span class="priority {priority_class}">{_h(priority or "Unspecified")} review priority</span></div>'
        f'<div class="interpretation"><h4>What changed</h4><p>{_h(finding.get("what_changed"))}</p>'
        f'<h4>Why it may matter</h4><p>{_h(finding.get("why_it_may_matter"))}</p></div>'
        f'<div class="quote-grid">{_quote_html(finding, "old")}{_quote_html(finding, "new")}</div>'
        f'{context_html}<footer class="finding-footer"><span>Finding {_h(finding.get("finding_id"))}</span>'
        f'<span class="hash">SHA-256 {_h(finding.get("finding_sha256", "not recorded"))}</span></footer></article>'
    )


_CSS = """
:root{color-scheme:light;--ink:#132b3c;--muted:#4e6370;--paper:#f5f3ec;--card:#fffefa;--line:#ccd5d4;--teal:#076d66;--teal-soft:#e6f3ee;--red:#913c33;--red-soft:#fff0e9;--amber:#75520a;--amber-soft:#fff5d9}
*{box-sizing:border-box}html{font-size:16px}body{margin:0;background:var(--paper);color:var(--ink);font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;line-height:1.6}a{color:var(--teal);text-underline-offset:3px}a:hover{text-decoration-thickness:2px}a:focus-visible,summary:focus-visible{outline:3px solid #b57500;outline-offset:4px}.skip{position:absolute;left:16px;top:-100px;background:white;padding:10px;z-index:10}.skip:focus{top:12px}
.masthead{background:var(--ink);color:white;padding:24px max(24px,calc((100vw - 1140px)/2))}.brand{font-weight:800;letter-spacing:.02em;font-size:1.12rem}.masthead p{margin:2px 0 0;color:#cbd8df;font-size:.86rem}.wrap{max-width:1188px;margin:0 auto;padding:36px 24px 64px}.hero{padding-bottom:28px;border-bottom:1px solid var(--line)}.eyebrow{text-transform:uppercase;font-size:.73rem;font-weight:750;letter-spacing:.095em;color:var(--muted);margin:0 0 8px}.hero h1{font-size:clamp(2rem,5vw,3.4rem);line-height:1.1;letter-spacing:-.04em;margin:14px 0 16px;max-width:850px}.hero .lead{font-size:1.12rem;max-width:780px;color:var(--muted);margin:0 0 20px}.tags{display:flex;flex-wrap:wrap;gap:8px}.tag,.priority{display:inline-block;border:1px solid var(--line);border-radius:30px;padding:4px 11px;font-size:.75rem;font-weight:700}.tag.synthetic{background:var(--amber-soft);border-color:#d9be78;color:var(--amber)}.mode-note{margin-top:16px;font-size:.86rem;color:var(--muted)}.mode-note p{margin:4px 0}.status{margin:28px 0 22px;padding:20px 24px;border-left:5px solid var(--teal);background:var(--teal-soft);border-radius:0 8px 8px 0}.status h2{margin:0 0 5px;font-size:1.2rem}.status p{margin:0}.status.incomplete{border-color:var(--amber);background:var(--amber-soft)}.status.failed{border-color:var(--red);background:var(--red-soft)}.status.empty{border-color:var(--muted);background:#e9eeed}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:22px 0 32px}.metric{padding:16px 20px;border:1px solid var(--line);background:var(--card);border-radius:8px}.metric strong{display:block;font-size:1.8rem;line-height:1.2}.metric span{font-size:.8rem;color:var(--muted)}
.section-heading{font-size:1.4rem;letter-spacing:-.02em;margin:32px 0 6px}.section-intro{margin:0 0 18px;color:var(--muted);font-size:.93rem}.sources{display:grid;grid-template-columns:1fr 1fr;gap:16px}.source-card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:22px}.source-card h3{margin:0 0 14px;font-size:1.12rem}.source-meta{margin:0;font-size:.85rem}.source-meta div{display:grid;grid-template-columns:155px 1fr;gap:12px;margin:6px 0}.source-meta dt{color:var(--muted)}.source-meta dd{margin:0;overflow-wrap:anywhere}.source-link{margin:16px 0 0;font-size:.85rem}.scope{padding:16px 0 0;color:var(--muted);font-size:.85rem}.scope p{margin:6px 0}.scope strong{color:var(--ink)}
.finding{margin:18px 0 26px;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}.finding-top{display:flex;align-items:flex-start;gap:15px;padding:24px 24px 0}.finding-number{color:var(--teal);font-size:1.4rem;font-weight:800;line-height:1.3}.finding-heading{flex:1;min-width:0}.finding-heading h3{margin:0;font-size:1.28rem;line-height:1.35;overflow-wrap:anywhere}.finding-heading .eyebrow{font-size:.65rem}.priority{white-space:nowrap}.priority.high{color:var(--red);background:var(--red-soft);border-color:#d2a397}.priority.medium{color:var(--amber);background:var(--amber-soft);border-color:#d9be78}.priority.low{color:var(--teal);background:var(--teal-soft);border-color:#91bbb4}.interpretation{padding:18px 24px 20px}.interpretation h4{font-size:.78rem;margin:12px 0 3px;color:var(--muted)}.interpretation p{margin:0;overflow-wrap:anywhere}.quote-grid{display:grid;grid-template-columns:1fr 1fr;border-top:1px solid var(--line)}.quote-pane{padding:20px 24px;min-width:0}.quote-pane.old{background:#fbf3ee}.quote-pane.new{background:#eff7f1;border-left:1px solid var(--line)}.quote-label{display:flex;justify-content:space-between;gap:16px;font-size:.78rem;color:var(--muted);margin-bottom:12px}.quote-label h4{margin:0;color:var(--ink);font-size:.8rem}.quote-label span{overflow-wrap:anywhere}.quotation{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;word-break:normal;font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;font-size:.85rem;line-height:1.7}.quotation code{font-family:inherit}.offset{font-size:.68rem;color:var(--muted);margin:13px 0 0}.no-counterpart{font-size:.85rem;font-style:italic;color:var(--muted);margin:0}.finding-footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;padding:12px 24px;font-size:.68rem;color:var(--muted);border-top:1px solid var(--line)}.hash{overflow-wrap:anywhere}.context{padding:16px 24px;border-top:1px solid var(--line)}summary{cursor:pointer;font-size:.85rem;font-weight:650}.context-label{font-size:.75rem;color:var(--muted)}.additional .finding{border-radius:8px}.additional .finding-top{padding-top:20px}.additional .finding-heading h3{font-size:1.1rem}
.notice{background:var(--card);border:1px solid var(--line);padding:20px 24px;border-radius:8px}.notice p:first-child{margin-top:0}.notice p:last-child{margin-bottom:0}.held-item{padding:18px 0;border-bottom:1px solid var(--line)}.held-item:last-child{border-bottom:0}.held-item h3{font-size:1rem;margin:0 0 8px}.held-item ul{margin:0;padding-left:22px}.held-item li{overflow-wrap:anywhere}.muted{color:var(--muted)}.audit-note{font-size:.85rem;color:var(--muted)}.provenance{margin-top:32px;padding-top:22px;border-top:1px solid var(--line)}.provenance dl{font-size:.8rem}.provenance dt{font-weight:700;margin-top:12px}.provenance dd{margin-left:0;overflow-wrap:anywhere}.machine-json{white-space:pre-wrap;overflow-wrap:anywhere;background:#e9eeed;padding:16px;border-radius:6px;font-size:.75rem}.page-footer{font-size:.76rem;color:var(--muted);margin-top:30px}.empty-panel{padding:28px;border:1px dashed #9eafae;border-radius:10px;color:var(--muted)}
@media(max-width:760px){.wrap{padding:26px 18px 40px}.masthead{padding:20px 18px}.sources,.quote-grid{grid-template-columns:1fr}.quote-pane.new{border-left:0;border-top:1px solid var(--line)}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.finding-top{flex-wrap:wrap;padding:20px 18px 0}.finding-heading{min-width:calc(100% - 50px)}.priority{margin-left:40px}.interpretation,.quote-pane,.context{padding-left:18px;padding-right:18px}.source-meta div{grid-template-columns:135px 1fr;gap:8px}.finding-footer{padding-left:18px;padding-right:18px}.status{padding:17px 18px}.hero h1{max-width:100%}}
@media print{body{background:white}.wrap{max-width:none;padding:18px 0}.masthead{background:white;color:var(--ink);padding:0 0 12px;border-bottom:2px solid var(--ink)}.masthead p{color:var(--muted)}.skip{display:none}.finding,.source-card,.status{break-inside:avoid}.finding{border-color:#a4b0b5}.sources,.quote-grid{grid-template-columns:1fr 1fr}.quote-pane.new{border-top:0;border-left:1px solid var(--line)}a{color:inherit}.page-footer{border-top:1px solid var(--line);padding-top:12px}}
"""


def render_html(report: Mapping[str, Any]) -> str:
    """Render a standalone accessible report without active or remote content."""
    pair = _mapping(report.get("pair"))
    old, new = _mapping(pair.get("old")), _mapping(pair.get("new"))
    findings = _items(report.get("findings"))
    counts = _mapping(report.get("counts"))
    scope = _mapping(pair.get("scope"))
    acquired = bool(_mapping(report.get("provenance")).get("source_acquisition"))
    kind, status_title, status_detail = _status(report)
    mode_title, mode_detail = _mode(report)
    origin = _origin(pair)
    bill = _text(new.get("bill_number") or old.get("bill_number") or "Bill comparison")
    title = f"{bill} · Government Watch evidence report"
    chunks = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta name="referrer" content="no-referrer">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'; object-src \'none\'">',
        f'<title>{_h(title)}</title><style>{_CSS}</style></head><body>',
        '<a class="skip" href="#report">Skip to evidence report</a>',
        '<header class="masthead"><div class="brand">GOVERNMENT WATCH</div><p>Read the change. Check the evidence.</p></header>',
        '<main id="report" class="wrap"><header class="hero">',
        '<p class="eyebrow">Canadian federal bills · Evidence report</p>',
        f'<h1>{_h(bill)}<br>What changed between versions?</h1>',
        '<p class="lead">Source wording, review outcomes, and limitations in one place.</p>',
        '<div class="tags">',
        f'<span class="tag {"synthetic" if pair.get("origin") == "synthetic" else ""}">{_h(origin)}</span>',
        f'<span class="tag">{_h(mode_title)}</span>',
        f'<span class="tag">Alpha {_h(report.get("tool_version", "version unspecified"))}</span></div>',
        f'<div class="mode-note"><p>{_h(mode_detail)}</p>',
    ]
    if pair.get("origin") == "synthetic":
        chunks.append('<p><strong>Illustrative fixture only.</strong> The text below is synthetic and does not describe an actual bill.</p>')
    if _has_directional_controls(report):
        chunks.append(f'<p class="audit-note">{_h(_DISPLAY_NOTE)}</p>')
    chunks.extend([
        '</div></header>',
        f'<section class="status {kind}" aria-labelledby="status-heading"><h2 id="status-heading">{status_title}</h2><p>{status_detail}</p></section>',
        '<div class="metrics" aria-label="Review counts">',
    ])
    for key, label in (("proposed", "Proposed candidates"), ("approved", "Accepted by checks"), ("rejected", "Held or rejected"), ("unreviewed", "Unreviewed candidates")):
        chunks.append(f'<div class="metric"><strong>{_number(counts.get(key))}</strong><span>{label}</span></div>')
    chunks.extend([
        '</div><section aria-labelledby="sources-heading"><h2 class="section-heading" id="sources-heading">The compared versions</h2>',
        '<p class="section-intro">' + (
            'Bill identity, stage and dates were cross-checked between retained HTML and XML.'
            if acquired else 'Bill identity and version dates come from the supplied pair.'
        ) + '</p><div class="sources">',
        _source_html("old", old), _source_html("new", new), '</div><div class="scope">',
        f'<p><strong>Declared scope:</strong> {_h(scope.get("kind", "unspecified"))} · {_h(scope.get("description", "Not described"))}</p>',
        f'<p>{_h(_BUNDLE_SOURCE_NOTE if acquired else _SOURCE_NOTE)}</p>'
        f'<p>{_h(_BUNDLE_SCOPE_NOTE if acquired else _SCOPE_NOTE)}</p></div></section>',
    ])
    featured = _featured_count(report, findings)
    if findings:
        chunks.append('<section aria-labelledby="findings-heading"><h2 class="section-heading" id="findings-heading">Approved findings</h2>')
        chunks.append('<p class="section-intro">Priority indicates where to focus review. It is not a legal conclusion, risk score, or prediction.</p>')
        for number, finding in enumerate(findings[:featured], 1):
            chunks.append(_finding_html(_mapping(finding), number))
        chunks.append('</section>')
        if featured < len(findings):
            chunks.append('<section class="additional" aria-labelledby="additional-heading"><h2 class="section-heading" id="additional-heading">Additional approved findings</h2>')
            chunks.append('<p class="section-intro">All remaining accepted findings are shown. The display limit affects prominence only.</p>')
            for number, finding in enumerate(findings[featured:], featured + 1):
                chunks.append(_finding_html(_mapping(finding), number))
            chunks.append('</section>')
    else:
        chunks.append('<section class="empty-panel" aria-label="No accepted findings"><strong>No accepted findings to display.</strong><br>Check the review status, coverage, and rejected candidates before drawing a conclusion.</section>')
    rejected = [_mapping(item) for item in _items(report.get("reviews")) if _mapping(item).get("accepted") is not True]
    if rejected:
        chunks.append('<section aria-labelledby="held-heading"><h2 class="section-heading" id="held-heading">Held and rejected candidates</h2><p class="section-intro">These candidates are not approved findings and are excluded from the findings above.</p><div class="notice">')
        for review in rejected:
            chunks.append(f'<article class="held-item"><h3>Candidate {_h(review.get("finding_id", "unspecified"))} · not accepted</h3><ul>')
            chunks.extend(f'<li>{_h(reason)}</li>' for reason in _reasons(review))
            chunks.append('</ul>')
            fix = _mapping(review.get("audit")).get("suggested_fix")
            if fix:
                chunks.append(f'<p class="audit-note">Reviewer suggestion, not an applied correction: {_h(fix)}</p>')
            chunks.append('</article>')
        chunks.append('</div></section>')
    chunks.append('<section aria-labelledby="limits-heading"><h2 class="section-heading" id="limits-heading">Coverage and limitations</h2><div class="notice">')
    coverage = _mapping(report.get("coverage"))
    chunks.append('<ul>')
    for key, label in (("input_complete", "Supplied scope marked complete"), ("analyst_complete", "Analyst reported coverage complete"), ("candidate_limit_reached", "Candidate limit reached")):
        value = coverage.get(key)
        answer = "Yes" if value is True else "No" if value is False else "Not recorded"
        chunks.append(f'<li>{label}: <strong>{answer}</strong>.</li>')
    for limitation in _items(report.get("limitations")):
        chunks.append(f'<li>{_h(limitation)}</li>')
    chunks.append('</ul>')
    errors = _items(report.get("errors"))
    if errors:
        chunks.append('<h3>Recorded errors</h3><ul>')
        chunks.extend(f'<li>{_h(error)}</li>' for error in errors)
        chunks.append('</ul>')
    chunks.append('</div></section><section class="provenance" aria-labelledby="provenance-heading"><h2 class="section-heading" id="provenance-heading">Record and provenance</h2>')
    chunks.append('<p class="section-intro">Hashes identify the supplied bytes or structured records used by this run; they do not authenticate the source or prove an interpretation.</p><dl>')
    records = [
        ("Comparison ID", report.get("comparison_id")),
        ("Pair SHA-256", report.get("pair_sha256")),
        ("Earlier source SHA-256", _mapping(report.get("source_hashes")).get("old")),
        ("Later source SHA-256", _mapping(report.get("source_hashes")).get("new")),
        ("Schema / tool version", f"{_text(report.get('schema_version'))} / {_text(report.get('tool_version'))}"),
    ]
    for label, value in records:
        chunks.append(f'<dt>{label}</dt><dd>{_h(value) or "Not recorded"}</dd>')
    chunks.append('</dl>')
    provenance = report.get("provenance")
    if provenance:
        chunks.append('<details><summary>Run metadata</summary><pre class="machine-json"><code>')
        chunks.append(_h(json.dumps(provenance, ensure_ascii=False, indent=2, sort_keys=True)))
        chunks.append('</code></pre></details>')
    chunks.append('</section><footer class="page-footer">Government Watch alpha · A reproducible wording review, not a legal-effect determination. All approved findings remain visible in this report.</footer></main></body></html>')
    return "".join(chunks)


def render_markdown(report: Mapping[str, Any]) -> str:
    """Render the same evidence and status in a portable, inert Markdown report."""
    pair = _mapping(report.get("pair"))
    old, new = _mapping(pair.get("old")), _mapping(pair.get("new"))
    scope, counts = _mapping(pair.get("scope")), _mapping(report.get("counts"))
    acquired = bool(_mapping(report.get("provenance")).get("source_acquisition"))
    findings = _items(report.get("findings"))
    _, status_title, status_detail = _status(report)
    mode_title, mode_detail = _mode(report)
    bill = new.get("bill_number") or old.get("bill_number") or "Bill comparison"
    lines = [
        f"# Government Watch · {_md(bill)}", "",
        "Source wording, review outcomes, and limitations in one place.", "",
        f"**{_md(_origin(pair))} · {_md(mode_title)} · Alpha {_md(report.get('tool_version'))}**", "",
        mode_detail, "",
    ]
    if pair.get("origin") == "synthetic":
        lines.extend(["**Illustrative fixture only.** The text below is synthetic and does not describe an actual bill.", ""])
    if _has_directional_controls(report):
        lines.extend([_DISPLAY_NOTE, ""])
    lines.extend([f"## {status_title}", "", status_detail, "", "| Review count | Total |", "| --- | ---: |"])
    for key, label in (("proposed", "Proposed candidates"), ("approved", "Accepted by checks"), ("rejected", "Held or rejected"), ("unreviewed", "Unreviewed candidates")):
        lines.append(f"| {label} | {_number(counts.get(key))} |")
    lines.extend(["", "## The compared versions", "", "| Metadata | Earlier version | Later version |", "| --- | --- | --- |"])
    for key, label in (("version_label", "Version"), ("published_at", "Published"), ("bill_number", "Bill"), ("parliament", "Parliament"), ("session", "Session"), ("language", "Language"), ("completeness", "Supplied completeness")):
        lines.append(f"| {label} | {_md(old.get(key, 'Unknown'))} | {_md(new.get(key, 'Unknown'))} |")
    lines.extend([
        "", f"Earlier source: {_link_markdown(old.get('source_url'))}", "",
        f"Later source: {_link_markdown(new.get('source_url'))}", "",
        f"**Declared scope:** {_md(scope.get('kind', 'unspecified'))} · {_md(scope.get('description', 'Not described'))}", "",
        _BUNDLE_SOURCE_NOTE if acquired else _SOURCE_NOTE, "",
        _BUNDLE_SCOPE_NOTE if acquired else _SCOPE_NOTE, "",
    ])
    featured = _featured_count(report, findings)
    if findings:
        lines.extend(["## Approved findings", "", "Priority indicates where to focus review. It is not a legal conclusion, risk score, or prediction.", ""])
    else:
        lines.extend(["## No accepted findings to display", "", "Check the review status, coverage, and rejected candidates before drawing a conclusion.", ""])
    for number, value in enumerate(findings, 1):
        if number == featured + 1:
            lines.extend(["## Additional approved findings", "", "All remaining accepted findings are shown. The display limit affects prominence only.", ""])
        finding = _mapping(value)
        category = _CATEGORY_LABELS.get(_text(finding.get("category")), finding.get("category"))
        lines.extend([
            f"### {number}. {_md(finding.get('headline', 'Untitled finding'))}", "",
            f"**{_md(finding.get('review_priority'))} review priority** · {_md(category)} · {_md(finding.get('change_type'))}", "",
            f"**What changed:** {_md(finding.get('what_changed'))}", "",
            f"**Why it may matter:** {_md(finding.get('why_it_may_matter'))}", "",
        ])
        for side, heading in (("old", "Before"), ("new", "After")):
            lines.extend([f"#### {heading} · {_md(finding.get(f'{side}_clause') or 'No clause reference')}", ""])
            quote = finding.get(f"{side}_quote")
            if quote is None:
                lines.extend(["No quoted counterpart supplied.", ""])
            else:
                lines.extend([_fence(quote), "", _span_note(_mapping(finding.get("evidence")).get(side)), ""])
        for context_value in _items(finding.get("context_quotes")):
            context = _mapping(context_value)
            lines.extend([f"**Supporting context · {_md(context.get('side'))} · {_md(context.get('role'))}**", "", _fence(context.get("quote")), ""])
        lines.extend([f"Finding: {_md(finding.get('finding_id'))}", "", f"Finding SHA\u002d256: {_md(finding.get('finding_sha256', 'not recorded'))}", ""])
    rejected = [_mapping(item) for item in _items(report.get("reviews")) if _mapping(item).get("accepted") is not True]
    if rejected:
        lines.extend(["## Held and rejected candidates", "", "These candidates are not approved findings and are excluded from the findings above.", ""])
        for review in rejected:
            lines.extend([f"### Candidate {_md(review.get('finding_id', 'unspecified'))} · not accepted", ""])
            lines.extend(f"- {_md(reason)}" for reason in _reasons(review))
            lines.append("")
            fix = _mapping(review.get("audit")).get("suggested_fix")
            if fix:
                lines.extend([f"Reviewer suggestion, not an applied correction: {_md(fix)}", ""])
    lines.extend(["## Coverage and limitations", ""])
    coverage = _mapping(report.get("coverage"))
    for key, label in (("input_complete", "Supplied scope marked complete"), ("analyst_complete", "Analyst reported coverage complete"), ("candidate_limit_reached", "Candidate limit reached")):
        value = coverage.get(key)
        answer = "Yes" if value is True else "No" if value is False else "Not recorded"
        lines.append(f"- {label}: **{answer}**.")
    lines.extend(f"- {_md(limitation)}" for limitation in _items(report.get("limitations")))
    lines.append("")
    if _items(report.get("errors")):
        lines.extend(["### Recorded errors", ""])
        lines.extend(f"- {_md(error)}" for error in _items(report.get("errors")))
        lines.append("")
    lines.extend(["## Record and provenance", "", "Hashes identify the supplied bytes or structured records used by this run; they do not authenticate the source or prove an interpretation.", ""])
    for label, value in (
        ("Comparison ID", report.get("comparison_id")),
        ("Pair SHA-256", report.get("pair_sha256")),
        ("Earlier source SHA-256", _mapping(report.get("source_hashes")).get("old")),
        ("Later source SHA-256", _mapping(report.get("source_hashes")).get("new")),
        ("Schema / tool version", f"{_text(report.get('schema_version'))} / {_text(report.get('tool_version'))}"),
    ):
        lines.append(f"- {label}: {_md(value) or 'Not recorded'}")
    lines.append("")
    if report.get("provenance"):
        lines.extend(["### Run metadata", "", _fence(json.dumps(report["provenance"], ensure_ascii=False, indent=2, sort_keys=True)), ""])
    lines.extend(["Government Watch alpha · A reproducible wording review, not a legal-effect determination. All approved findings remain visible in this report.", ""])
    return "\n".join(lines)
