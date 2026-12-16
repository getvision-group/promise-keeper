"""What every connector yields: a piece of conversation to read promises from."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Utterance:
    speaker: str
    text: str
    is_me: bool = False


@dataclass
class SourceItem:
    source: str                 # gmail | outlook | readai | fireflies | transcript
    ref: str                    # stable id in that source (message id, meeting id)
    title: str                  # subject or meeting title
    date: str                   # ISO datetime the conversation happened
    kind: str = "email"         # email | meeting
    url: str = ""
    author: str = ""            # email sender
    author_is_me: bool = False  # True for mail the user sent
    recipients: list[str] = field(default_factory=list)
    text: str = ""              # email body (quoted replies removed)
    utterances: list[Utterance] = field(default_factory=list)  # meeting transcript
    action_items: list[str] = field(default_factory=list)      # recorder's own action items, if any

    def as_prompt_text(self) -> str:
        if self.kind == "meeting":
            lines = [f"{'[ME] ' if u.is_me else ''}{u.speaker}: {u.text}" for u in self.utterances]
            body = "\n".join(lines) or self.text
            if self.action_items:
                body += "\n\nAction items noted by the recorder:\n" + "\n".join(f"- {a}" for a in self.action_items)
            return f"MEETING: {self.title}\nDATE: {self.date}\n\n{body}"
        who = "ME" if self.author_is_me else self.author
        to = ", ".join(self.recipients)
        return f"EMAIL: {self.title}\nDATE: {self.date}\nFROM: {who}\nTO: {to}\n\n{self.text}"


def strip_quoted(body: str) -> str:
    """Drop quoted history from an email body so old promises are not re-read."""
    out = []
    for line in body.splitlines():
        s = line.strip()
        if s.startswith(">"):
            continue
        if (s.startswith("On ") and s.endswith("wrote:")) or s.startswith("-----Original Message-----") \
                or s.startswith("From:") and out:
            break
        out.append(line)
    return "\n".join(out).strip()
