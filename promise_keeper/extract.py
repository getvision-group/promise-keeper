"""Find promises in an email or a meeting.

Two engines:
- `claude`: Claude reads the conversation and returns structured promises (best quality).
- `rules`: a small, offline pattern matcher (no API key, no data leaves the machine).

`extract()` picks Claude when ANTHROPIC_API_KEY (or an `ant auth login` profile) is
available and the `claude` extra is installed, otherwise the rules.
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta

from .connectors.base import SourceItem
from .store import Promise

MODEL = os.environ.get("PROMISE_KEEPER_MODEL", "claude-opus-5-5")

# ---------------------------------------------------------------- due dates --
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def parse_due(text: str, made: date) -> tuple[str | None, str]:
    """Return (ISO date, the words used) for the first deadline phrase in text."""
    t = text.lower()
    m = re.search(r"\b(today|tonight|eod|end of (?:the )?day|cob)\b", t)
    if m:
        return made.isoformat(), m.group(0)
    m = re.search(r"\btomorrow\b", t)
    if m:
        return (made + timedelta(days=1)).isoformat(), m.group(0)
    m = re.search(r"\b(?:by |on |this |next )?(" + "|".join(WEEKDAYS) + r")\b", t)
    if m:
        target = WEEKDAYS.index(m.group(1))
        days = (target - made.weekday()) % 7 or 7
        if "next " + m.group(1) in t and days < 7:
            days += 7
        return (made + timedelta(days=days)).isoformat(), m.group(0).strip()
    m = re.search(r"\b(end of (?:the )?week|eow|this week)\b", t)
    if m:
        return (made + timedelta(days=(4 - made.weekday()) % 7)).isoformat(), m.group(0)
    m = re.search(r"\bnext week\b", t)
    if m:
        return (made + timedelta(days=7 - made.weekday() + 4)).isoformat(), m.group(0)
    m = re.search(r"\b(end of (?:the )?month|eom)\b", t)
    if m:
        nxt = (made.replace(day=28) + timedelta(days=4)).replace(day=1)
        return (nxt - timedelta(days=1)).isoformat(), m.group(0)
    m = re.search(r"\bin (\d{1,2}|a|two|three) (day|week)s?\b", t)
    if m:
        n = {"a": 1, "two": 2, "three": 3}.get(m.group(1)) or int(m.group(1))
        return (made + timedelta(days=n * (7 if m.group(2) == "week" else 1))).isoformat(), m.group(0)
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", t) \
        or re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* (\d{1,2})(?:st|nd|rd|th)?\b", t)
    if m:
        a, b = m.groups()
        day, mon = (int(a), MONTHS[b]) if a.isdigit() else (int(b), MONTHS[a])
        try:
            d = date(made.year, mon, day)
        except ValueError:
            return None, ""
        if d < made - timedelta(days=30):
            d = d.replace(year=made.year + 1)
        return d.isoformat(), m.group(0)
    return None, ""


# ------------------------------------------------------------------- rules --
COMMIT = re.compile(
    r"\b(i'll|i will|i'm going to|i am going to|let me|i can send|i promise|we'll|we will|"
    r"i'll make sure|will get back|will follow up|will send|will share|will intro(?:duce)?)\b",
    re.I,
)
SOFT = re.compile(r"\b(maybe|might|could|if i have time|would love to|hope to|not sure)\b", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _clean(sentence: str) -> str:
    s = re.sub(r"^\s*(?:and|so|ok(?:ay)?|sure|great|yes)[,\s]+", "", sentence.strip(), flags=re.I)
    return s[:1].upper() + s[1:].rstrip(" .")


def extract_rules(item: SourceItem, me: str = "") -> list[Promise]:
    made = _made_date(item)
    found: list[Promise] = []

    def consider(text: str, direction: str, counterparty: str) -> None:
        for sent in SENT_SPLIT.split(text):
            if len(sent) < 12 or "?" in sent or not COMMIT.search(sent) or SOFT.search(sent):
                continue
            due, due_text = parse_due(sent, made)
            found.append(_promise(item, _clean(sent), direction, counterparty, due, due_text, sent.strip(), 0.55))

    if item.kind == "meeting":
        others = sorted({u.speaker for u in item.utterances if not u.is_me})
        for u in item.utterances:
            consider(u.text, "mine" if u.is_me else "theirs", ", ".join(others) if u.is_me else u.speaker)
    else:
        if item.author_is_me:
            consider(item.text, "mine", ", ".join(item.recipients))
        else:
            consider(item.text, "theirs", item.author)
    return found


# ------------------------------------------------------------------ claude --
SYSTEM = """You read one email or one meeting transcript and list the promises in it.

A promise is a specific commitment someone made to do something for someone else:
send, share, introduce, review, call back, pay, deliver, decide, follow up. Include
commitments with or without a deadline. Leave out vague intentions ("we should grab
coffee sometime"), questions, conditional offers that were not accepted, tasks someone
merely asked for without anyone agreeing, and things already done in the same text.

For each promise give:
- text: the commitment as a short imperative line, max 15 words ("Send Maria the Q3 model").
- direction: "mine" if the user made it, "theirs" if someone made it to the user.
  In emails FROM: ME is the user. In meetings, lines marked [ME] are the user.
  Ignore promises between two other people.
- counterparty: the person it was made to (mine) or by (theirs). Name, or email if no name.
- due_text: the deadline words as said ("by Friday", "next week"), or "".
- due: that deadline as YYYY-MM-DD, resolved from the conversation date, or null.
- quote: the exact sentence it came from.
- confidence: 0 to 1, how clearly this is a real commitment.

Return an empty list when there are none. Do not invent promises."""


def extract_claude(item: SourceItem, me: str = "") -> list[Promise]:
    import anthropic
    from pydantic import BaseModel, Field

    class Found(BaseModel):
        text: str
        direction: str = Field(pattern="^(mine|theirs)$")
        counterparty: str
        due_text: str
        due: str | None
        quote: str
        confidence: float

    class Result(BaseModel):
        promises: list[Found]

    client = anthropic.Anthropic()
    user = f"The user is: {me or 'the mailbox owner'}.\n\n{item.as_prompt_text()}"
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        output_config={"effort": "low"},
        # If a safety classifier declines, the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": user}],
        output_format=Result,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        return []
    out = []
    for f in response.parsed_output.promises:
        due = f.due if f.due and re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.due) else None
        out.append(_promise(item, f.text, f.direction, f.counterparty, due, f.due_text, f.quote, f.confidence))
    return out


# ------------------------------------------------------------------ public --
def claude_available() -> bool:
    try:
        import anthropic  # noqa: F401
        import pydantic  # noqa: F401
    except ImportError:
        return False
    if os.environ.get("PROMISE_KEEPER_ENGINE") == "rules":
        return False
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("PROMISE_KEEPER_ENGINE") == "claude")


def extract(item: SourceItem, me: str = "", min_confidence: float = 0.5) -> list[Promise]:
    engine = extract_claude if claude_available() else extract_rules
    return [p for p in engine(item, me) if p.confidence >= min_confidence]


def _made_date(item: SourceItem) -> date:
    try:
        return datetime.fromisoformat(item.date.replace("Z", "+00:00")).date()
    except ValueError:
        return date.today()


def _promise(item, text, direction, counterparty, due, due_text, quote, confidence) -> Promise:
    return Promise(
        text=text, direction=direction, counterparty=counterparty, due=due, due_text=due_text,
        quote=quote, source=item.source, source_ref=item.ref, source_title=item.title,
        source_url=item.url, made_at=item.date, confidence=round(float(confidence), 2),
    )
