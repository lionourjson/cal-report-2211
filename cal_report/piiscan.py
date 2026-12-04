"""Format-based personal-data scan for rendered report text."""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Finding:
    kind: str
    line: int
    column: int
    value: str
    context: str


PATTERNS = (
    ("手机号格式", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("统一社会信用代码格式", re.compile(r"(?<![0-9A-Z])[0-9A-Z]{18}(?![0-9A-Z])")),
    ("电子邮件地址格式", re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
)


def scan(text: str) -> list[Finding]:
    findings: list[Finding] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in PATTERNS:
            for match in pattern.finditer(line):
                start, end = match.span()
                findings.append(Finding(kind, line_no, start + 1, match.group(), line[max(0, start - 24):min(len(line), end + 24)]))
    return sorted(findings, key=lambda item: (item.line, item.column, item.kind))


def format_findings(findings: list[Finding], source: str) -> str:
    rows = [f"PII_SCAN_REJECTED: 在 {source} 中发现 {len(findings)} 处格式命中"]
    rows.extend(f"- {item.kind}: 文件={source}, 行={item.line}, 列={item.column}, 命中={item.value!r}, 上下文={item.context!r}" for item in findings)
    return "\n".join(rows)
