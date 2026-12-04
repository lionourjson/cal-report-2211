"""Small dependency-free SVG charts embedded directly into the HTML."""
from html import escape


def bars(title: str, labels: list[str], values: list[float], *, width: int = 540, height: int = 210, max_value: float | None = None, intervals: list[tuple[float, float]] | None = None) -> str:
    top, bottom, left, right = 35, height - 35, 52, width - 18
    ceiling = max_value or max([*values, *(hi for _, hi in intervals or [])], default=1) * 1.15 or 1
    slot = (right - left) / max(1, len(values))
    scale = (bottom - top) / ceiling
    shapes = [f'<svg role="img" aria-label="{escape(title)}" viewBox="0 0 {width} {height}">', f'<text class="chart-title" x="{left}" y="20">{escape(title)}</text>', f'<line class="axis" x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}"/>']
    for i, (label, value) in enumerate(zip(labels, values)):
        x = left + i * slot + slot * .2
        bw = slot * .58
        y = bottom - value * scale
        shapes.append(f'<rect class="bar" x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{max(0, value * scale):.1f}"/>')
        if intervals:
            lo, hi = intervals[i]
            cx = x + bw / 2
            shapes.append(f'<line class="ci" x1="{cx:.1f}" y1="{bottom-hi*scale:.1f}" x2="{cx:.1f}" y2="{bottom-lo*scale:.1f}"/><line class="ci" x1="{cx-4:.1f}" y1="{bottom-hi*scale:.1f}" x2="{cx+4:.1f}" y2="{bottom-hi*scale:.1f}"/>')
        shapes.append(f'<text class="value" x="{x+bw/2:.1f}" y="{max(top+12,y-5):.1f}" text-anchor="middle">{value:.3f}</text>')
        shapes.append(f'<text class="label" x="{x+bw/2:.1f}" y="{bottom+17}" text-anchor="middle">{escape(label)}</text>')
    shapes.append('</svg>')
    return ''.join(shapes)


def comparison(title: str, current: dict[str, float], candidate: dict[str, float]) -> str:
    labels = list(current)
    return bars(title, labels, [current[key] for key in labels], max_value=1.0) + bars(title + "（候选）", labels, [candidate[key] for key in labels], max_value=1.0)
