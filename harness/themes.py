"""Color, typography, layout, and venue-matched icon tokens for publication-grade scientific scenes."""

from copy import deepcopy


_BASE_FORBIDDEN_ICON = (
    "NO gradients, NO 3D extrusion or bevels, NO glossy highlights, NO drop shadows, "
    "NO bounding frame/card, NO cute cartoon mascot faces, STRICTLY ZERO text/letters/numbers/watermarks"
)

_THEMES = {
    # ------------------------------------------------------------------
    # Four flagship publication-grade top-venue masters (flat matte, restrained corners, 0 shadows)
    # ------------------------------------------------------------------
    "nature_editorial": {
        "venue_family": "Nature / Science / Cell / PNAS",
        "style_policy": "publication_flat",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#1F2933", "muted": "#52606D", "outline": "#9AA5B1",
            "surface_start": "#F7F8F7", "surface_end": "#F7F8F7",
            "accent": "#1B5E4B", "secondary": "#3A5A78", "highlight": "#EBF2EF",
            "shadow": "#1F2933", "paper": "#FFFFFF", "guide": "#7B8794",
            "series_1": "#1B5E4B", "series_2": "#3A5A78", "series_3": "#A64438",
            "series_4": "#9A7432", "series_5": "#6B5B7B",
        },
        "group_radius_pt": 0.0, "radius_pt": 1.5, "max_group_radius_pt": 1.5, "max_box_radius_pt": 2.0,
        "outline_pt": 0.6, "line_pt": 1.0, "icon_line_pt": 1.1,
        "shadow_opacity": 0.0,
        "icon_style": {
            "venue": "Nature / Science editorial print",
            "style_prompt": (
                "restrained flat 2D scientific journal editorial glyph, fine uniform technical linework, "
                "matte low-saturation flat solid fills only, sharp architectural corners (0-1.5pt visual radius)"
            ),
            "grayscale_required": False,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    "neurips_ml": {
        "venue_family": "NeurIPS / ICML / ICLR / CVPR / ICCV / ECCV",
        "style_policy": "publication_flat",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#1E293B", "muted": "#516173", "outline": "#A3B1BF",
            "surface_start": "#F6F8FA", "surface_end": "#F6F8FA",
            "accent": "#2E5B88", "secondary": "#1E6F73", "highlight": "#EAF1F7",
            "shadow": "#1E293B", "paper": "#FFFFFF", "guide": "#7C8B99",
            "series_1": "#2E5B88", "series_2": "#1E6F73", "series_3": "#B55D3D",
            "series_4": "#567A4B", "series_5": "#6D597A",
        },
        "group_radius_pt": 2.0, "radius_pt": 2.5, "max_group_radius_pt": 2.5, "max_box_radius_pt": 3.0,
        "outline_pt": 0.7, "line_pt": 1.1, "icon_line_pt": 1.2,
        "shadow_opacity": 0.0,
        "icon_style": {
            "venue": "NeurIPS / ICML / CVPR publication",
            "style_prompt": (
                "minimalist flat 2D academic schematic symbol, clean uniform medium-fine strokes, "
                "matte low-saturation duotone flat solid fills only, restrained subtle corners (1.5-2pt visual radius), "
                "abstract technical/analytical geometry rather than cartoon mascots"
            ),
            "grayscale_required": False,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    "acl_compact": {
        "venue_family": "ACL / EMNLP / NAACL / KDD / SIGIR / WWW",
        "style_policy": "publication_flat",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#1F2D3D", "muted": "#566676", "outline": "#A8B5C2",
            "surface_start": "#F7F9FB", "surface_end": "#F7F9FB",
            "accent": "#2C5E8A", "secondary": "#1A6B6E", "highlight": "#EDF3F7",
            "shadow": "#1F2D3D", "paper": "#FFFFFF", "guide": "#7E8D9B",
            "series_1": "#1A6B6E", "series_2": "#2C5E8A", "series_3": "#9E6A22",
            "series_4": "#684B84", "series_5": "#A65336",
        },
        "group_radius_pt": 1.5, "radius_pt": 2.0, "max_group_radius_pt": 2.5, "max_box_radius_pt": 3.0,
        "outline_pt": 0.65, "line_pt": 1.0, "icon_line_pt": 1.15,
        "shadow_opacity": 0.0,
        "icon_style": {
            "venue": "ACL / EMNLP / KDD two-column publication",
            "style_prompt": (
                "crisp minimalist flat 2D academic editorial glyph designed for crisp legibility at 12-18pt print size, "
                "clean uniform fine-medium strokes, 2-3 matte low-saturation solid colors only, "
                "restrained sharp-editorial corners (1-1.5pt visual radius), serious analytical iconography"
            ),
            "grayscale_required": False,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    "ieee_systems": {
        "venue_family": "IEEE Transactions / OSDI / SOSP / SIGCOMM / S&P / ICSE",
        "style_policy": "publication_flat",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#17212B", "muted": "#4B5966", "outline": "#8C9AA6",
            "surface_start": "#F4F6F8", "surface_end": "#F4F6F8",
            "accent": "#1D4B7A", "secondary": "#334E68", "highlight": "#E8EEF3",
            "shadow": "#17212B", "paper": "#FFFFFF", "guide": "#6E7D8B",
            "series_1": "#1D4B7A", "series_2": "#2B665A", "series_3": "#9E3B33",
            "series_4": "#5B4B7A", "series_5": "#485766",
        },
        "group_radius_pt": 0.0, "radius_pt": 1.0, "max_group_radius_pt": 1.5, "max_box_radius_pt": 1.5,
        "outline_pt": 0.75, "line_pt": 1.05, "icon_line_pt": 1.15,
        "shadow_opacity": 0.0,
        "icon_style": {
            "venue": "IEEE / ACM systems engineering print",
            "style_prompt": (
                "austere flat 2D technical engineering schematic glyph, crisp uniform dark ink strokes, "
                "sharp architectural corners (0-1pt visual radius), high-contrast flat matte fill that stays 100% legible in grayscale/B&W print"
            ),
            "grayscale_required": True,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    # ------------------------------------------------------------------
    # Legacy theme names retained for backward compatibility with v3.0-v3.2 scenes/tests
    # ------------------------------------------------------------------
    "academic_editorial": {
        "venue_family": "Legacy academic editorial (compat)",
        "style_policy": "legacy",
        "default_gradient": True,
        "default_elevation": 0,
        "palette": {
            "ink": "#162B3D", "muted": "#4B6277", "outline": "#A8BCCB",
            "surface_start": "#FFFFFF", "surface_end": "#EDF5FA",
            "accent": "#107C7A", "secondary": "#4059AF", "highlight": "#D9EEF7",
            "shadow": "#123653", "paper": "#FFFFFF", "guide": "#8298AD",
            "series_1": "#137E80", "series_2": "#4F60BA", "series_3": "#BD6552",
            "series_4": "#5C8847", "series_5": "#8556A0",
        },
        "group_radius_pt": 2.0, "radius_pt": 2.5, "max_group_radius_pt": 2.5, "max_box_radius_pt": 3.0,
        "outline_pt": 0.7, "line_pt": 1.1, "icon_line_pt": 1.2,
        "shadow_opacity": 0.035,
        "icon_style": {
            "venue": "Academic editorial print",
            "style_prompt": (
                "clean flat 2D academic editorial vector-style glyph, crisp uniform linework, "
                "matte solid fills, restrained subtle corners (1.5-2pt visual radius)"
            ),
            "grayscale_required": False,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    "nature_clean": {
        "venue_family": "Legacy Nature clean (compat)",
        "style_policy": "legacy",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#162D29", "muted": "#4D6360", "outline": "#A4BBB2",
            "surface_start": "#FFFFFF", "surface_end": "#EDF7F1",
            "accent": "#176F60", "secondary": "#9B4E53", "highlight": "#DEF1E7",
            "shadow": "#184738", "paper": "#FFFFFF", "guide": "#849A91",
            "series_1": "#217A67", "series_2": "#A95061", "series_3": "#546CA8",
            "series_4": "#937337", "series_5": "#756197",
        },
        "group_radius_pt": 0.0, "radius_pt": 1.5, "max_group_radius_pt": 2.0, "max_box_radius_pt": 2.5,
        "outline_pt": 0.65, "line_pt": 1.05, "icon_line_pt": 1.15,
        "shadow_opacity": 0.028,
        "icon_style": {
            "venue": "Nature editorial print",
            "style_prompt": (
                "restrained flat 2D scientific editorial glyph, fine uniform linework, "
                "matte solid natural colors, sharp corners"
            ),
            "grayscale_required": False,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    "neurips_vivid": {
        "venue_family": "Legacy NeurIPS vivid (compat)",
        "style_policy": "legacy",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#222341", "muted": "#525579", "outline": "#ABA8D0",
            "surface_start": "#FFFFFF", "surface_end": "#EFEDFB",
            "accent": "#6353CB", "secondary": "#067F87", "highlight": "#E6DBFA",
            "shadow": "#31265E", "paper": "#FFFFFF", "guide": "#8C8DB0",
            "series_1": "#6A50C7", "series_2": "#0F8994", "series_3": "#C45068",
            "series_4": "#9A6C22", "series_5": "#4374BA",
        },
        "group_radius_pt": 2.0, "radius_pt": 2.5, "max_group_radius_pt": 2.5, "max_box_radius_pt": 3.0,
        "outline_pt": 0.75, "line_pt": 1.15, "icon_line_pt": 1.2,
        "shadow_opacity": 0.038,
        "icon_style": {
            "venue": "NeurIPS publication",
            "style_prompt": (
                "minimalist flat 2D academic geometric symbol, uniform fine strokes, "
                "matte solid fills, restrained 1.5-2pt corners"
            ),
            "grayscale_required": False,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
    "ieee_crisp": {
        "venue_family": "Legacy IEEE crisp (compat)",
        "style_policy": "legacy",
        "default_gradient": False,
        "default_elevation": 0,
        "palette": {
            "ink": "#122941", "muted": "#526475", "outline": "#A9BCCD",
            "surface_start": "#FFFFFF", "surface_end": "#EDF3F9",
            "accent": "#135BA0", "secondary": "#247963", "highlight": "#DEEEFB",
            "shadow": "#1D3C5C", "paper": "#FFFFFF", "guide": "#8093A5",
            "series_1": "#205D9F", "series_2": "#247C67", "series_3": "#AA5438",
            "series_4": "#7357A0", "series_5": "#537485",
        },
        "group_radius_pt": 0.0, "radius_pt": 1.0, "max_group_radius_pt": 1.5, "max_box_radius_pt": 2.0,
        "outline_pt": 0.75, "line_pt": 1.1, "icon_line_pt": 1.15,
        "shadow_opacity": 0.025,
        "icon_style": {
            "venue": "IEEE print",
            "style_prompt": (
                "austere flat 2D engineering schematic symbol, crisp uniform strokes, "
                "sharp 0-1pt corners, grayscale-legible matte solid fill"
            ),
            "grayscale_required": True,
            "forbidden": _BASE_FORBIDDEN_ICON,
        },
    },
}

VENUE_THEMES = ("nature_editorial", "neurips_ml", "acl_compact", "ieee_systems")
THEME_NAMES = tuple(_THEMES)


def load_theme(name):
    if not isinstance(name, str) or name not in _THEMES:
        raise ValueError(f"Unknown theme {name!r}; choose {', '.join(THEME_NAMES)}")
    return deepcopy(_THEMES[name])
