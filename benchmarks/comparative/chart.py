"""Render the published latency chart from the saved pytest-benchmark runs."""

import argparse
import json
from pathlib import Path
from statistics import median

from benchmarks.report import parse_run


PANELS = (
    ("Warm singleton (C2)", "c2_singleton", 1, "ns"),
    ("Request with async cleanup (C4)", "c4_request_lifecycle", 100, "µs"),
    ("Checkout graph (C7)", "c7_checkout", 1, "µs"),
    ("Cold initialization (C5)", "c5_cold_first_resolve", 1, "µs"),
)
RIVALS = ("dependency_injector", "that_depends", "dishka", "wireup")


def render_chart(runs: list[dict]) -> str:
    parsed = [parse_run(run) for run in runs]
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 910" role="img" aria-labelledby="title description">',
        '<title id="title">Dependency injection latency</title>',
        '<desc id="description">Four horizontal bar charts showing median latency. Shorter is faster. Exact values appear in the tables on the performance page.</desc>',
        '<rect width="640" height="910" rx="8" fill="#ffffff"/>',
        '<g font-family="system-ui, sans-serif" fill="#172334">',
        '<text x="20" y="28" font-size="15" font-weight="600">Median latency · shorter is faster</text>',
    ]
    y = 55
    for title, scenario, divisor, unit in PANELS:
        variants = (
            [("modern-di (reference)", scenario + "_by_ref", "modern_di"),
             ("modern-di (type)", scenario + "_by_type", "modern_di")]
            if scenario == "c2_singleton"
            else [("modern-di", scenario, "modern_di")]
        )
        variants.extend((name.replace("_", "-"), scenario, name) for name in RIVALS)
        scale = 1e9 if unit == "ns" else 1e6
        values = [
            (label, median(run[(key, framework)] for run in parsed) / divisor * scale, framework)
            for label, key, framework in variants
        ]
        maximum = max(value for _, value, _ in values)
        elements.append(f'<text x="20" y="{y}" font-size="17" font-weight="700">{title}</text>')
        y += 14
        for label, value, framework in values:
            width = value / maximum * 330
            color = "#1768ac" if framework == "modern_di" else "#8a9db2"
            formatted = f"{value:.0f}" if unit == "ns" else f"{value:.2f}"
            elements.extend([
                f'<text x="20" y="{y + 17}" font-size="13">{label}</text>',
                f'<rect x="194" y="{y + 4}" width="{width:.2f}" height="15" rx="2" fill="{color}"/>',
                f'<text x="535" y="{y + 17}" font-size="13">{formatted} {unit}</text>',
            ])
            y += 29
        y += 33
    elements.extend(['</g>', '</svg>'])
    return "\n".join(elements) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    args.output.write_text(render_chart([json.loads(path.read_text()) for path in args.runs]))
