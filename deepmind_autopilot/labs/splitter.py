"""Split lab instructions into tasks without calling an API."""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(
    r"(?im)^(?:task\s+\d+[^\n]*|step\s+\d+[^\n]*|\d+[\.\)]\s+\S[^\n]*)$"
)


@dataclass(frozen=True)
class TaskDraft:
    id: str
    title: str
    detail: str
    code: str = ""
    explanation: str = ""
    validation: str = ""


def split_instructions(instructions: str) -> list[TaskDraft]:
    text = instructions.strip()
    if not text:
        return []
    matches = list(_HEADING.finditer(text))
    if not matches:
        return [TaskDraft(id="1", title="Lab task", detail=text)]
    drafts: list[TaskDraft] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.start() : end].strip()
        title = match.group(0).strip()[:160]
        drafts.append(TaskDraft(id=str(index + 1), title=title, detail=body))
    return drafts
