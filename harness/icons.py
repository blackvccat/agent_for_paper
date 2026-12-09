"""Original local 24-unit scientific icons in a rounded monoline style."""

# Each contour has a semantic fill role. Line-only glyphs use the same
# rounded caps and joins as the rest of the figure.
ICONS = {
    "dataset": (
        ("surface", "M4 7 C4 4 20 4 20 7 V17 C20 20 4 20 4 17 Z"),
        ("line", "M4 7 C4 10 20 10 20 7 M4 12 C4 15 20 15 20 12"),
    ),
    "matrix": (
        ("surface", "M4 5 H20 Q21 5 21 6 V18 Q21 19 20 19 H4 Q3 19 3 18 V6 Q3 5 4 5 Z"),
        ("line", "M9 5 V19 M15 5 V19 M3 10 H21 M3 14 H21"),
    ),
    "timeseries": (
        ("line", "M4 5 V19 H21 M6 15 C8 14 8 10 10 10 S13 14 15 11 S18 7 20 8"),
    ),
    "neural_layers": (
        ("line", "M7 6 L17 9 M7 6 L17 15 M7 12 L17 9 M7 12 L17 15 M7 18 L17 9 M7 18 L17 15"),
        ("surface", "M5 6 A2 2 0 1 0 9 6 A2 2 0 1 0 5 6 Z M5 12 A2 2 0 1 0 9 12 A2 2 0 1 0 5 12 Z M5 18 A2 2 0 1 0 9 18 A2 2 0 1 0 5 18 Z"),
        ("surface", "M15 9 A2 2 0 1 0 19 9 A2 2 0 1 0 15 9 Z M15 15 A2 2 0 1 0 19 15 A2 2 0 1 0 15 15 Z"),
    ),
    "encoder": (
        ("surface", "M5 5 L19 9 V15 L5 19 Z"),
        ("line", "M2.5 12 H5 M19 12 H21.5"),
    ),
    "branch": (
        ("line", "M5 12 H10 Q12 12 12 10 V8 Q12 6 14 6 H19 M10 12 Q12 12 12 14 V16 Q12 18 14 18 H19"),
        ("line", "M17 4 L19 6 L17 8 M17 16 L19 18 L17 20"),
    ),
    "ranking": (
        ("line", "M5 4 V20 M3 17 L5 20 L7 17 M10 6 H20 M10 12 H17 M10 18 H14"),
    ),
    "balance": (
        ("line", "M12 4 V20 M7 20 H17 M4 7 H20 M6 7 L3 13 Q6 17 9 13 Z M18 7 L15 13 Q18 17 21 13 Z"),
    ),
    "sliders": (
        ("line", "M4 7 H10 M14 7 H20 M4 12 H6 M10 12 H20 M4 17 H14 M18 17 H20"),
        ("surface", "M10 5 H14 V9 H10 Z M6 10 H10 V14 H6 Z M14 15 H18 V19 H14 Z"),
    ),
    "feedback_loop": (
        ("line", "M19 9 A7.5 7.5 0 1 0 19 15 M19 4 V9 H14"),
    ),
    "target": (
        ("line", "M20 12 A8 8 0 1 1 4 12 A8 8 0 1 1 20 12 M16 12 A4 4 0 1 1 8 12 A4 4 0 1 1 16 12"),
        ("line", "M12 12 L18 6"),
    ),
    "chart_line": (
        ("line", "M4 4 V20 H20 M7 16 L11 10 L15 13 L20 6 M17 6 H20 V9"),
    ),
    "histogram": (
        ("line", "M4 4 V20 H21"),
        ("surface", "M7 17 V12 H10 V17 Z M12 17 V7 H15 V17 Z M17 17 V10 H20 V17 Z"),
    ),
    "check": (("line", "M5 12 L10 17 L19 7"),),
    "lock": (
        ("line", "M8 11 V8 A4 4 0 0 1 16 8 V11 M12 14 V17"),
        ("surface", "M7 11 H17 Q18 11 18 12 V19 H6 V12 Q6 11 7 11 Z"),
        ("line", "M12 14 V16"),
    ),
    "tensor_cube": (
        ("secondary", "M6 7 L13 4 L20 7 L13 10 Z"),
        ("surface", "M6 7 L13 10 V18 L6 15 Z"),
        ("accent", "M13 10 L20 7 V15 L13 18 Z"),
        ("line", "M4 11 V17 L11 20 M6 12 L13 15 L20 12"),
    ),
}

ALIASES = {"data_matrix": "matrix", "window": "timeseries",
           "time_window": "timeseries", "feedback": "feedback_loop"}


def contours(name):
    name = ALIASES.get(name, name)
    if name not in ICONS:
        raise ValueError(f"Unknown icon {name!r}; choose one of {', '.join(ICONS)}")
    return ICONS[name]
