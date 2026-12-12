from html import escape


def draw_log(job: dict, arms: list[dict], min_drop: float) -> str:
    """Draw both arms at a common scale, keeping each station in its own column."""
    label = escape(job["title"])
    credit = escape(job["sources"]["terrain"]["credit"])
    if any(ord(c) < 32 or ord(c) in (65534, 65535) for c in label + credit):
        raise ValueError("Use single-line title and credit without control characters")
    if len(job["sources"]["terrain"]["credit"]) > 84:
        raise ValueError(
            "Use a terrain credit of 84 characters or fewer for the figure"
        )
    count = max(arm["stationCount"] for arm in arms)
    x_step = min(42, 1330 / count)
    y_max = max(0.1, min_drop, *(max(arm["series"]["clearanceM"]) for arm in arms))
    # Keep narrow marks in vector space rather than pooling or rounding stations.
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000" viewBox="0 0 1600 1000">',
        f"<title>{label} — cross-sections</title>",
        '<rect width="1600" height="1000" fill="#f8f6ec"/>',
        '<g font-family="Helvetica,Arial,sans-serif" fill="#20261f">',
        '<text x="64" y="71" font-size="29" font-weight="bold">Dip below both sides</text>',
        f'<text x="64" y="121" font-size="22">{label}</text>',
        '<path d="M64 150H1536" stroke="#a2a69b"/>',
    ]
    for i, arm in enumerate(arms):
        h = arm["series"]
        bottom = 407 + i * 338
        span = arm["stationCount"]
        width = span * x_step
        end = 140 + width
        cutoff = bottom - 153 * (min_drop / y_max)
        y = bottom - 195
        parts.extend(
            [
                f'<text x="64" y="{y}" font-family="Georgia,serif" font-size="39">Arm {i + 1}</text>',
                (
                    f'<text x="1536" y="{y}" font-size="25" text-anchor="end">'
                    f"{arm['hitCount']} of {span} stations   /   Longest span: {arm['longestRunM']} m</text>"
                ),
                f'<path d="M140 {bottom}H{end:.4f}" stroke="#858978" stroke-width="2"/>',
                f'<text x="125" y="{bottom - 144}" text-anchor="end" font-size="20">{y_max:.3g} m</text>',
                f'<text x="125" y="{bottom + 5}" text-anchor="end" font-size="20">0</text>',
            ]
        )
        step = max(1, round(160 / x_step))
        for d in range(span):
            x = 140 + (d + 0.5) * x_step
            if d % step == 0:
                parts.append(
                    f'<text x="{x:.4f}" y="{bottom + 37}" text-anchor="middle" font-size="21">{d} m</text>'
                )
            # Positive edge minima illustrate why a drop alone is insufficient.
            height = 153 * max(0, h["clearanceM"][d]) / y_max
            color = "#c5371c" if h["hit"][d] else "#828a78"
            parts.append(
                f'<rect x="{x - x_step * 0.38:.5f}" y="{bottom - height:.5f}" '
                f'width="{x_step * 0.76:.5f}" height="{height:.5f}" fill="{color}">'
                f"<title>Arm {i + 1}, {d} m: {h['clearanceM'][d]:.3f} m; "
                f"offset {h['minimumOffsetM'][d]:+g} m</title></rect>"
            )
        parts.append(
            f'<path d="M140 {cutoff:.4f}H{end:.4f}" stroke="#c5371c" stroke-dasharray="6 6" stroke-width="2"/>'
        )
    parts.extend(
        [
            '<path d="M64 827H1536" stroke="#a2a69b"/>',
            f'<text x="64" y="873" font-size="25">Red: minimum inside ±4 m and at least {min_drop:.6g} m below both flanks at ±6 m. Only positive drops shown.</text>',
            '<text x="64" y="916" font-size="24">Distance from the bend at 1 m intervals. The surface profile cannot establish age or origin.</text>',
            f'<text x="64" y="963" font-size="20">{credit}</text>',
            "</g></svg>",
        ]
    )
    return "\n".join(parts)
