"""Color and style tokens for point-based scientific figure scenes."""

from copy import deepcopy


_THEMES = {
    "academic_editorial": {
        "palette": {
            "ink": "#162B3D", "muted": "#4B6277", "outline": "#A8BCCB",
            "surface_start": "#FFFFFF", "surface_end": "#EDF5FA",
            "accent": "#107C7A", "secondary": "#4059AF", "highlight": "#D9EEF7",
            "shadow": "#123653", "paper": "#FFFFFF", "guide": "#8298AD",
            "series_1": "#137E80", "series_2": "#4F60BA", "series_3": "#BD6552",
            "series_4": "#5C8847", "series_5": "#8556A0",
        },
        "radius_pt": 9, "outline_pt": 0.75, "line_pt": 1.35, "icon_line_pt": 1.5,
        "shadow_opacity": 0.035,
    },
    "nature_clean": {
        "palette": {
            "ink": "#162D29", "muted": "#4D6360", "outline": "#A4BBB2",
            "surface_start": "#FFFFFF", "surface_end": "#EDF7F1",
            "accent": "#176F60", "secondary": "#9B4E53", "highlight": "#DEF1E7",
            "shadow": "#184738", "paper": "#FFFFFF", "guide": "#849A91",
            "series_1": "#217A67", "series_2": "#A95061", "series_3": "#546CA8",
            "series_4": "#937337", "series_5": "#756197",
        },
        "radius_pt": 7, "outline_pt": 0.65, "line_pt": 1.2, "icon_line_pt": 1.5,
        "shadow_opacity": 0.028,
    },
    "neurips_vivid": {
        "palette": {
            "ink": "#222341", "muted": "#525579", "outline": "#ABA8D0",
            "surface_start": "#FFFFFF", "surface_end": "#EFEDFB",
            "accent": "#6353CB", "secondary": "#067F87", "highlight": "#E6DBFA",
            "shadow": "#31265E", "paper": "#FFFFFF", "guide": "#8C8DB0",
            "series_1": "#6A50C7", "series_2": "#0F8994", "series_3": "#C45068",
            "series_4": "#9A6C22", "series_5": "#4374BA",
        },
        "radius_pt": 10, "outline_pt": 0.8, "line_pt": 1.5, "icon_line_pt": 1.5,
        "shadow_opacity": 0.038,
    },
    "ieee_crisp": {
        "palette": {
            "ink": "#122941", "muted": "#526475", "outline": "#A9BCCD",
            "surface_start": "#FFFFFF", "surface_end": "#EDF3F9",
            "accent": "#135BA0", "secondary": "#247963", "highlight": "#DEEEFB",
            "shadow": "#1D3C5C", "paper": "#FFFFFF", "guide": "#8093A5",
            "series_1": "#205D9F", "series_2": "#247C67", "series_3": "#AA5438",
            "series_4": "#7357A0", "series_5": "#537485",
        },
        "radius_pt": 5, "outline_pt": 0.85, "line_pt": 1.25, "icon_line_pt": 1.5,
        "shadow_opacity": 0.025,
    },
}

THEME_NAMES = tuple(_THEMES)


def load_theme(name):
    if not isinstance(name, str) or name not in _THEMES:
        raise ValueError(f"Unknown theme {name!r}; choose {', '.join(THEME_NAMES)}")
    return deepcopy(_THEMES[name])
