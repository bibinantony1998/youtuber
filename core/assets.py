"""Procedural SVG/PNG original asset kit generator for 9:16 flat 2D cartoon explainers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cairosvg

from core.config import read_json, resolve_path, write_json

INK = "#1E293B"
STROKE_W = 8


@dataclass(frozen=True)
class CharacterSpec:
    id: str
    role: str
    skin: str
    skin_shadow: str
    hair_color: str
    hair_style: str
    outfit_style: str
    outfit_primary: str
    outfit_secondary: str
    accessory: str = "none"


CHARACTERS: list[CharacterSpec] = [
    # Original 8 characters
    CharacterSpec("maya", "Founder & Strategist", "#D99B72", "#C48258", "#2B2118", "bob", "blazer", "#0D9488", "#F8FAFC", "glasses"),
    CharacterSpec("arjun", "Engineer & Builder", "#C68652", "#A96E3E", "#1E1B18", "curly", "hoodie", "#2563EB", "#93C5FD", "none"),
    CharacterSpec("elena", "Historian & Storyteller", "#F4C2A1", "#DFAA88", "#5C3A21", "bun", "cardigan", "#D97706", "#FEF3C7", "none"),
    CharacterSpec("vikram", "Executive & Investor", "#B87A52", "#9D613B", "#1F2937", "parted", "suit", "#334155", "#DC2626", "mustache"),
    CharacterSpec("kenji", "Scientist & Researcher", "#F2C6A7", "#DBAD8C", "#18181B", "spiky", "labcoat", "#F8FAFC", "#10B981", "goggles"),
    CharacterSpec("zara", "Economist & Analyst", "#7A4B31", "#613821", "#141414", "braided_crown", "turtleneck", "#7C3AED", "#DDD6FE", "earrings"),
    CharacterSpec("leo", "Artisan & Inventor", "#E0AC82", "#C79065", "#4A2E1B", "wavy", "apron", "#EA580C", "#FEFCE8", "none"),
    CharacterSpec("nora", "Journalist & Explorer", "#A96F47", "#8E5834", "#291D16", "short_side", "trench", "#15803D", "#DCFCE7", "beret"),
    # 16 New characters for a richer, more diverse cast (total: 24)
    CharacterSpec("priya", "AI Researcher & Data Scientist", "#C9895B", "#AE7045", "#1C1917", "ponytail", "sweater_vest", "#4F46E5", "#E0E7FF", "headset"),
    CharacterSpec("marcus", "Economist & Central Banker", "#6B4226", "#53311A", "#1C1917", "bald_beard", "suit", "#1E293B", "#0EA5E9", "monocle"),
    CharacterSpec("sofia", "Aerospace Engineer & Pilot", "#E6B28E", "#CE9873", "#3B2416", "long_straight", "pilot_uniform", "#1E3A8A", "#FACC15", "sunglasses"),
    CharacterSpec("omar", "Supply Chain & Maritime Captain", "#B97D56", "#9E6440", "#1F2937", "buzzcut", "vest_field", "#0F766E", "#CCFBF1", "cap"),
    CharacterSpec("amara", "Climate Scientist & Ecologist", "#6E3F24", "#552F19", "#111111", "afro", "parka", "#16A34A", "#FEF08A", "scarf"),
    CharacterSpec("lucas", "Architect & Urban Planner", "#F3C7AA", "#DBA988", "#6B4423", "pompadour", "jacket_leather", "#374151", "#F59E0B", "glasses"),
    CharacterSpec("hana", "Robotics Designer & Maker", "#F5D0B5", "#DCAC8D", "#1E1B4B", "twin_buns", "overalls", "#0284C7", "#FEF3C7", "headphones"),
    CharacterSpec("diego", "Chef & Food Entrepreneur", "#D4956A", "#BA7C52", "#271A12", "slicked_back", "chef_coat", "#FFFFFF", "#DC2626", "mustache"),
    CharacterSpec("fatima", "Physician & Biotech Founder", "#C28760", "#A66E49", "#1F2937", "hijab", "scrubs", "#0D9488", "#E2E8F0", "stethoscope"),
    CharacterSpec("raj", "Industrialist & FinTech Builder", "#B6764E", "#9C5E39", "#141414", "turban", "kurta", "#D97706", "#FEF3C7", "badge"),
    CharacterSpec("claire", "Judge & Policy Historian", "#F0BEA0", "#D69E7E", "#92400E", "curly_bob", "cape_academic", "#1E1B4B", "#FACC15", "necklace"),
    CharacterSpec("kofi", "Sports Analyst & Coach", "#5C3620", "#452614", "#111827", "dreadlocks", "jersey", "#DC2626", "#FFFFFF", "bandana"),
    CharacterSpec("lin", "Venture Investor & Mentor", "#F3CCA8", "#DAB08A", "#18181B", "side_braid", "kimono_modern", "#BE185D", "#FCE7F3", "earrings"),
    CharacterSpec("mateo", "Documentary Filmmaker & Host", "#CE8E63", "#B4754B", "#2D1E14", "wavy", "poncho", "#B45309", "#FDE68A", "scarf"),
    CharacterSpec("aisha", "Cybersecurity & Quantum Lead", "#8D5534", "#724224", "#171717", "mohawk_soft", "jacket_leather", "#0F172A", "#22D3EE", "goggles"),
    CharacterSpec("theo", "Philosopher & Professor", "#ECC0A4", "#D3A487", "#64748B", "parted", "cardigan", "#7C2D12", "#FFEDD5", "bowtie"),
]

EXPRESSIONS = [
    # Original 6
    "neutral",
    "happy",
    "thinking",
    "surprised",
    "determined",
    "worried",
    # 12 New expressive emotions (total: 18)
    "excited",
    "skeptical",
    "confident",
    "shocked",
    "sad",
    "angry",
    "confused",
    "proud",
    "laughing",
    "focused",
    "inspired",
    "curious",
]

# Dynamic character motion / animation presets supported by render.py and script.py
CHARACTER_ACTIONS = [
    "float_bob",
    "walk_in_left",
    "walk_in_right",
    "bounce",
    "talk_nod",
    "pace",
    "jump_celebrate",
    "lean_in",
    "shake_head",
    "slide_swap",
    "wave_sway",
    "entrance_pop",
]

BACKGROUNDS: list[dict[str, Any]] = [
    # Original 18
    {"id": "office_modern", "label": "Modern Startup Office", "sky_top": "#E0F2FE", "sky_bot": "#BAE6FD", "wall": "#F8FAFC", "accent": "#0284C7", "floor": "#E2E8F0", "motif": "office"},
    {"id": "boardroom", "label": "Executive Boardroom", "sky_top": "#0F172A", "sky_bot": "#1E293B", "wall": "#1E293B", "accent": "#38BDF8", "floor": "#334155", "motif": "boardroom"},
    {"id": "workshop_garage", "label": "Founder Garage Workshop", "sky_top": "#FEF3C7", "sky_bot": "#FDE68A", "wall": "#FFFBEB", "accent": "#B45309", "floor": "#D6D3D1", "motif": "garage"},
    {"id": "factory_floor", "label": "Industrial Factory Floor", "sky_top": "#E2E8F0", "sky_bot": "#CBD5E1", "wall": "#F1F5F9", "accent": "#F97316", "floor": "#94A3B8", "motif": "factory"},
    {"id": "city_skyline_day", "label": "Daytime City Skyline", "sky_top": "#7DD3FC", "sky_bot": "#E0F2FE", "wall": "#38BDF8", "accent": "#0369A1", "floor": "#64748B", "motif": "city_day"},
    {"id": "city_skyline_night", "label": "Night City Skyline", "sky_top": "#0F172A", "sky_bot": "#312E81", "wall": "#1E1B4B", "accent": "#FACC15", "floor": "#0F172A", "motif": "city_night"},
    {"id": "bank_vault", "label": "Central Bank & Vault", "sky_top": "#E2E8F0", "sky_bot": "#CBD5E1", "wall": "#F8FAFC", "accent": "#CA8A04", "floor": "#64748B", "motif": "vault"},
    {"id": "stock_exchange", "label": "Financial Trading Floor", "sky_top": "#1E293B", "sky_bot": "#0F172A", "wall": "#1E293B", "accent": "#10B981", "floor": "#334155", "motif": "exchange"},
    {"id": "library_archive", "label": "Historical Archive Library", "sky_top": "#FEF3C7", "sky_bot": "#FDE68A", "wall": "#FFFBEB", "accent": "#92400E", "floor": "#B45309", "motif": "library"},
    {"id": "university_lecture", "label": "University Lecture Hall", "sky_top": "#DCFCE7", "sky_bot": "#BBF7D0", "wall": "#F0FDF4", "accent": "#166534", "floor": "#CBD5E1", "motif": "lecture"},
    {"id": "lab_science", "label": "Science Research Lab", "sky_top": "#CCFBF1", "sky_bot": "#99F6E4", "wall": "#F0FDFA", "accent": "#0D9488", "floor": "#CBD5E1", "motif": "lab"},
    {"id": "server_room", "label": "Data Center & Servers", "sky_top": "#090D16", "sky_bot": "#111827", "wall": "#111827", "accent": "#06B6D4", "floor": "#1F2937", "motif": "server"},
    {"id": "cafe_idea", "label": "Neighborhood Idea Cafe", "sky_top": "#FFEDD5", "sky_bot": "#FED7AA", "wall": "#FFF7ED", "accent": "#C2410C", "floor": "#D6D3D1", "motif": "cafe"},
    {"id": "harbor_trade", "label": "Global Trade Harbor", "sky_top": "#FDBA74", "sky_bot": "#FEF08A", "wall": "#0284C7", "accent": "#0369A1", "floor": "#475569", "motif": "harbor"},
    {"id": "railroad_era", "label": "Vintage Rail Station", "sky_top": "#FDE68A", "sky_bot": "#FCA5A5", "wall": "#FEF2F2", "accent": "#991B1B", "floor": "#78716C", "motif": "railroad"},
    {"id": "space_launch", "label": "Aerospace Launchpad", "sky_top": "#0B1120", "sky_bot": "#1E3A8A", "wall": "#172554", "accent": "#F97316", "floor": "#334155", "motif": "space"},
    {"id": "courtroom_hall", "label": "Policy & Court Hall", "sky_top": "#F5F5F4", "sky_bot": "#E7E5E4", "wall": "#FAFAF9", "accent": "#78350F", "floor": "#A8A29E", "motif": "court"},
    {"id": "abstract_timeline", "label": "Editorial Story Backdrop", "sky_top": "#FFFDF7", "sky_bot": "#F1F5F9", "wall": "#FFFDF7", "accent": "#2563EB", "floor": "#E2E8F0", "motif": "timeline"},
    # 18 New backgrounds (total: 36)
    {"id": "hospital_clinic", "label": "Modern Medical & Biotech Lab", "sky_top": "#ECFEFF", "sky_bot": "#CFFAFE", "wall": "#F8FAFC", "accent": "#0891B2", "floor": "#CBD5E1", "motif": "hospital"},
    {"id": "airport_terminal", "label": "Global Aviation Terminal", "sky_top": "#BAE6FD", "sky_bot": "#E0F2FE", "wall": "#F1F5F9", "accent": "#2563EB", "floor": "#94A3B8", "motif": "airport"},
    {"id": "startup_stage", "label": "Keynote & Product Launch Stage", "sky_top": "#1E1B4B", "sky_bot": "#312E81", "wall": "#0F172A", "accent": "#F43F5E", "floor": "#1E293B", "motif": "stage"},
    {"id": "suburban_street", "label": "Neighborhood Main Street", "sky_top": "#93C5FD", "sky_bot": "#DBEAFE", "wall": "#EFF6FF", "accent": "#EA580C", "floor": "#94A3B8", "motif": "street"},
    {"id": "solar_farm", "label": "Renewable Energy & Solar Field", "sky_top": "#38BDF8", "sky_bot": "#FEF9C3", "wall": "#ECFCCB", "accent": "#16A34A", "floor": "#65A30D", "motif": "solar"},
    {"id": "construction_site", "label": "Mega Infrastructure Site", "sky_top": "#FDE68A", "sky_bot": "#FED7AA", "wall": "#FFFBEB", "accent": "#F59E0B", "floor": "#78716C", "motif": "construction"},
    {"id": "desert_ancient", "label": "Ancient Trade Route & Desert", "sky_top": "#FDBA74", "sky_bot": "#FEF08A", "wall": "#FCD34D", "accent": "#B45309", "floor": "#D97706", "motif": "desert"},
    {"id": "newsroom_tv", "label": "Broadcast Newsroom Studio", "sky_top": "#172554", "sky_bot": "#1E3A8A", "wall": "#0F172A", "accent": "#EF4444", "floor": "#334155", "motif": "newsroom"},
    {"id": "museum_gallery", "label": "Art & Innovation Museum", "sky_top": "#FAFAF9", "sky_bot": "#F5F5F4", "wall": "#FFFFFF", "accent": "#7C3AED", "floor": "#D6D3D1", "motif": "museum"},
    {"id": "supermarket_aisle", "label": "Retail & Consumer Market", "sky_top": "#FEFCE8", "sky_bot": "#ECFDF5", "wall": "#F8FAFC", "accent": "#10B981", "floor": "#E2E8F0", "motif": "market"},
    {"id": "farm_agri", "label": "Modern Agriculture & Farm", "sky_top": "#7DD3FC", "sky_bot": "#D9F99D", "wall": "#ECFCCB", "accent": "#DC2626", "floor": "#4D7C0F", "motif": "farm"},
    {"id": "ocean_deep", "label": "Deep Ocean & Submarine", "sky_top": "#0C4A6E", "sky_bot": "#075985", "wall": "#082F49", "accent": "#22D3EE", "floor": "#0F172A", "motif": "ocean"},
    {"id": "mountain_peak", "label": "Expedition Summit & Nature", "sky_top": "#60A5FA", "sky_bot": "#E0E7FF", "wall": "#F1F5F9", "accent": "#4F46E5", "floor": "#64748B", "motif": "mountain"},
    {"id": "printing_press", "label": "Historic Press & Media Room", "sky_top": "#FEF3C7", "sky_bot": "#E7E5E4", "wall": "#F5F5F4", "accent": "#78350F", "floor": "#78716C", "motif": "press"},
    {"id": "subway_metro", "label": "Underground Metro Transit", "sky_top": "#1E293B", "sky_bot": "#334155", "wall": "#475569", "accent": "#FACC15", "floor": "#1F2937", "motif": "metro"},
    {"id": "stadium_arena", "label": "Championship Sports Arena", "sky_top": "#0F172A", "sky_bot": "#1D4ED8", "wall": "#1E3A8A", "accent": "#22C55E", "floor": "#15803D", "motif": "stadium"},
    {"id": "kitchen_studio", "label": "Culinary & Food Tech Kitchen", "sky_top": "#FFF7ED", "sky_bot": "#FFEDD5", "wall": "#FFFFFF", "accent": "#EA580C", "floor": "#D6D3D1", "motif": "kitchen"},
    {"id": "quantum_lab", "label": "Quantum & Optics Laboratory", "sky_top": "#090D16", "sky_bot": "#2E1065", "wall": "#1E1B4B", "accent": "#A855F7", "floor": "#0F172A", "motif": "quantum"},
]

PROPS = [
    # Original 12
    "lightbulb",
    "rocket",
    "coin_stack",
    "chart_up",
    "chart_down",
    "document",
    "laptop",
    "globe",
    "clock",
    "megaphone",
    "trophy",
    "gear",
    # 12 New props (total: 24)
    "smartphone",
    "microchip",
    "satellite",
    "atom",
    "dna_helix",
    "banknote",
    "shield",
    "scale_justice",
    "solar_panel",
    "stethoscope_prop",
    "book_open",
    "compass",
]


def _render_svg_to_png(svg_text: str, svg_path: Path, png_path: Path, width: int, height: int) -> None:
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg_text, encoding="utf-8")
    cairosvg.svg2png(
        bytestring=svg_text.encode("utf-8"),
        write_to=str(png_path),
        output_width=width,
        output_height=height,
    )


def _body_svg(c: CharacterSpec) -> str:
    detail = ""
    if c.outfit_style == "blazer":
        detail = f"""
        <polygon points="250,118 205,118 228,245 250,245" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
        <polygon points="250,118 295,118 272,245 250,245" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
        <polygon points="250,130 236,195 250,235 264,195" fill="#F59E0B" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>
        """
    elif c.outfit_style == "hoodie":
        detail = f"""
        <path d="M175,130 Q250,175 325,130" fill="none" stroke="{c.outfit_secondary}" stroke-width="14" stroke-linecap="round"/>
        <line x1="226" y1="158" x2="226" y2="238" stroke="#F8FAFC" stroke-width="7" stroke-linecap="round"/>
        <line x1="274" y1="158" x2="274" y2="238" stroke="#F8FAFC" stroke-width="7" stroke-linecap="round"/>
        """
    elif c.outfit_style == "cardigan":
        detail = f"""
        <rect x="220" y="118" width="60" height="250" rx="18" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6"/>
        <circle cx="250" cy="195" r="7" fill="{INK}"/>
        <circle cx="250" cy="245" r="7" fill="{INK}"/>
        <circle cx="250" cy="295" r="7" fill="{INK}"/>
        """
    elif c.outfit_style == "suit":
        detail = f"""
        <polygon points="212,118 288,118 250,235" fill="#F8FAFC" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
        <polygon points="242,135 258,135 264,255 250,275 236,255" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>
        """
    elif c.outfit_style == "labcoat":
        detail = f"""
        <rect x="218" y="120" width="64" height="240" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6"/>
        <line x1="250" y1="120" x2="250" y2="395" stroke="{INK}" stroke-width="6"/>
        <rect x="292" y="215" width="46" height="55" rx="8" fill="#E2E8F0" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "turtleneck":
        detail = f"""
        <rect x="212" y="88" width="76" height="44" rx="14" fill="{c.outfit_primary}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <path d="M185,205 Q250,235 315,205" fill="none" stroke="{c.outfit_secondary}" stroke-width="6" stroke-linecap="round"/>
        """
    elif c.outfit_style == "apron":
        detail = f"""
        <rect x="190" y="165" width="120" height="225" rx="22" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6"/>
        <line x1="205" y1="120" x2="205" y2="175" stroke="{c.outfit_secondary}" stroke-width="10" stroke-linecap="round"/>
        <line x1="295" y1="120" x2="295" y2="175" stroke="{c.outfit_secondary}" stroke-width="10" stroke-linecap="round"/>
        <rect x="218" y="245" width="64" height="54" rx="10" fill="{c.outfit_primary}" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "trench":
        detail = f"""
        <polygon points="185,120 250,195 315,120" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
        <rect x="155" y="265" width="190" height="24" rx="10" fill="#B45309" stroke="{INK}" stroke-width="6"/>
        <rect x="234" y="261" width="32" height="32" rx="6" fill="#FACC15" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "sweater_vest":
        detail = f"""
        <polygon points="200,118 300,118 250,205" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
        <path d="M175,245 L250,210 L325,245 L250,280 Z" fill="{c.outfit_secondary}" opacity="0.22"/>
        <path d="M175,305 L250,270 L325,305 L250,340 Z" fill="{c.outfit_secondary}" opacity="0.22"/>
        """
    elif c.outfit_style == "pilot_uniform":
        detail = f"""
        <polygon points="215,118 285,118 250,220" fill="#F8FAFC" stroke="{INK}" stroke-width="6"/>
        <rect x="164" y="138" width="44" height="16" rx="6" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="4"/>
        <rect x="292" y="138" width="44" height="16" rx="6" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="4"/>
        <rect x="275" y="205" width="52" height="18" rx="6" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="4"/>
        <circle cx="250" cy="260" r="8" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="4"/>
        <circle cx="250" cy="306" r="8" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="4"/>
        """
    elif c.outfit_style == "vest_field":
        detail = f"""
        <rect x="220" y="118" width="60" height="275" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6"/>
        <rect x="166" y="235" width="42" height="58" rx="8" fill="#0D9488" stroke="{INK}" stroke-width="5"/>
        <rect x="292" y="235" width="42" height="58" rx="8" fill="#0D9488" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "parka":
        detail = f"""
        <line x1="250" y1="120" x2="250" y2="395" stroke="{INK}" stroke-width="8"/>
        <path d="M168,142 Q250,185 332,142" fill="none" stroke="{c.outfit_secondary}" stroke-width="18" stroke-linecap="round"/>
        <rect x="172" y="275" width="56" height="44" rx="10" fill="{c.outfit_secondary}" opacity="0.85" stroke="{INK}" stroke-width="5"/>
        <rect x="272" y="275" width="56" height="44" rx="10" fill="{c.outfit_secondary}" opacity="0.85" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "jacket_leather":
        detail = f"""
        <polygon points="182,118 248,215 215,118" fill="#64748B" stroke="{INK}" stroke-width="5"/>
        <polygon points="318,118 252,215 285,118" fill="#64748B" stroke="{INK}" stroke-width="5"/>
        <line x1="274" y1="168" x2="274" y2="395" stroke="{c.outfit_secondary}" stroke-width="9" stroke-linecap="round"/>
        <rect x="170" y="252" width="60" height="12" rx="5" fill="{c.outfit_secondary}"/>
        """
    elif c.outfit_style == "overalls":
        detail = f"""
        <rect x="186" y="196" width="128" height="202" rx="20" fill="{c.outfit_primary}" stroke="{INK}" stroke-width="6"/>
        <rect x="196" y="118" width="24" height="90" rx="8" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="5"/>
        <rect x="280" y="118" width="24" height="90" rx="8" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="5"/>
        <circle cx="208" cy="212" r="9" fill="#FACC15" stroke="{INK}" stroke-width="4"/>
        <circle cx="292" cy="212" r="9" fill="#FACC15" stroke="{INK}" stroke-width="4"/>
        <rect x="216" y="255" width="68" height="58" rx="10" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "chef_coat":
        detail = f"""
        <line x1="250" y1="120" x2="250" y2="395" stroke="{INK}" stroke-width="5" opacity="0.4"/>
        <circle cx="222" cy="186" r="8" fill="{INK}"/>
        <circle cx="278" cy="186" r="8" fill="{INK}"/>
        <circle cx="222" cy="240" r="8" fill="{INK}"/>
        <circle cx="278" cy="240" r="8" fill="{INK}"/>
        <circle cx="222" cy="294" r="8" fill="{INK}"/>
        <circle cx="278" cy="294" r="8" fill="{INK}"/>
        <path d="M196,122 Q250,164 304,122" fill="none" stroke="{c.outfit_secondary}" stroke-width="14" stroke-linecap="round"/>
        """
    elif c.outfit_style == "scrubs":
        detail = f"""
        <polygon points="212,118 288,118 250,185" fill="{c.skin}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>
        <rect x="282" y="218" width="52" height="52" rx="10" fill="{c.outfit_secondary}" opacity="0.8" stroke="{INK}" stroke-width="5"/>
        <line x1="308" y1="226" x2="308" y2="258" stroke="#DC2626" stroke-width="7" stroke-linecap="round"/>
        <line x1="292" y1="242" x2="324" y2="242" stroke="#DC2626" stroke-width="7" stroke-linecap="round"/>
        """
    elif c.outfit_style == "kurta":
        detail = f"""
        <rect x="234" y="120" width="32" height="128" rx="10" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="5"/>
        <circle cx="250" cy="154" r="5" fill="{INK}"/>
        <circle cx="250" cy="188" r="5" fill="{INK}"/>
        <circle cx="250" cy="222" r="5" fill="{INK}"/>
        <path d="M158,360 Q250,336 342,360" fill="none" stroke="{c.outfit_secondary}" stroke-width="10" stroke-linecap="round"/>
        """
    elif c.outfit_style == "cape_academic":
        detail = f"""
        <polygon points="150,145 250,192 350,145 332,395 168,395" fill="{c.outfit_primary}" stroke="{INK}" stroke-width="6"/>
        <rect x="226" y="122" width="48" height="270" fill="{c.outfit_secondary}" opacity="0.9" stroke="{INK}" stroke-width="5"/>
        """
    elif c.outfit_style == "jersey":
        detail = f"""
        <path d="M196,120 Q250,168 304,120" fill="none" stroke="{c.outfit_secondary}" stroke-width="12" stroke-linecap="round"/>
        <rect x="148" y="218" width="204" height="22" fill="{c.outfit_secondary}" opacity="0.9"/>
        <circle cx="250" cy="296" r="36" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="5"/>
        <rect x="242" y="274" width="16" height="44" rx="4" fill="{c.outfit_primary}"/>
        """
    elif c.outfit_style == "kimono_modern":
        detail = f"""
        <polygon points="192,118 250,248 166,248" fill="{c.outfit_secondary}" opacity="0.45"/>
        <line x1="196" y1="118" x2="296" y2="275" stroke="{c.outfit_secondary}" stroke-width="18" stroke-linecap="round"/>
        <line x1="304" y1="118" x2="204" y2="275" stroke="{INK}" stroke-width="6" opacity="0.35"/>
        <rect x="148" y="268" width="204" height="46" rx="10" fill="{c.outfit_secondary}" stroke="{INK}" stroke-width="6"/>
        """
    elif c.outfit_style == "poncho":
        detail = f"""
        <polygon points="132,165 250,115 368,165 344,368 250,398 156,368" fill="{c.outfit_primary}" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>
        <polyline points="154,265 186,240 218,265 250,240 282,265 314,240 346,265" fill="none" stroke="{c.outfit_secondary}" stroke-width="12" stroke-linejoin="round"/>
        <line x1="168" y1="316" x2="332" y2="316" stroke="#DC2626" stroke-width="12" stroke-linecap="round"/>
        """

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 500">
  <!-- Neck -->
  <rect x="224" y="65" width="52" height="68" rx="22" fill="{c.skin_shadow}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <!-- Left & Right Arms -->
  <path d="M150,145 Q102,225 122,325" fill="none" stroke="{c.outfit_primary}" stroke-width="52" stroke-linecap="round"/>
  <path d="M150,145 Q102,225 122,325" fill="none" stroke="{INK}" stroke-width="64" stroke-linecap="round" opacity="0.15"/>
  <circle cx="122" cy="336" r="24" fill="{c.skin}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <path d="M350,145 Q398,225 378,325" fill="none" stroke="{c.outfit_primary}" stroke-width="52" stroke-linecap="round"/>
  <circle cx="378" cy="336" r="24" fill="{c.skin}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <!-- Rounded Capsule Torso -->
  <rect x="145" y="112" width="210" height="295" rx="76" fill="{c.outfit_primary}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <!-- Subtle Highlight -->
  <path d="M168,175 Q172,132 212,128" fill="none" stroke="#FFFFFF" stroke-width="10" stroke-linecap="round" opacity="0.28"/>
  {detail}
  <!-- Waist Base / Legs -->
  <rect x="172" y="395" width="66" height="92" rx="22" fill="#1E293B" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <rect x="262" y="395" width="66" height="92" rx="22" fill="#1E293B" stroke="{INK}" stroke-width="{STROKE_W}"/>
</svg>"""


def _head_svg(c: CharacterSpec) -> str:
    back_hair = ""
    front_hair = ""
    if c.hair_style == "bob":
        back_hair = f'<path d="M74,195 Q70,310 112,328 L288,328 Q330,310 326,195 Q320,85 200,85 Q80,85 74,195 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
        front_hair = f'<path d="M90,175 Q145,105 235,122 Q290,132 312,175 Q275,92 200,90 Q120,92 90,175 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "curly":
        front_hair = f"""
        <circle cx="135" cy="118" r="36" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="185" cy="98" r="42" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="240" cy="105" r="38" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="282" cy="130" r="30" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        """
    elif c.hair_style == "bun":
        back_hair = f'<circle cx="200" cy="64" r="44" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
        front_hair = f'<path d="M88,180 Q130,96 200,96 Q270,96 312,180 Q255,134 200,140 Q145,134 88,180 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "parted":
        front_hair = f'<path d="M86,184 Q88,92 202,90 Q310,92 314,182 Q265,126 175,132 Q125,136 86,184 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "spiky":
        front_hair = f'<polygon points="88,176 112,95 154,122 198,68 238,118 286,88 312,176 260,138 200,145 140,138" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}" stroke-linejoin="round"/>'
    elif c.hair_style == "braided_crown":
        back_hair = f'<circle cx="200" cy="185" r="134" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
        front_hair = f'<path d="M88,175 Q145,105 200,110 Q255,105 312,175 Q255,135 200,138 Q145,135 88,175 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "wavy":
        front_hair = f'<path d="M84,182 Q105,84 200,88 Q295,84 316,182 Q272,132 225,144 Q180,124 135,148 Q105,138 84,182 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "short_side":
        front_hair = f'<path d="M88,182 Q98,96 200,96 Q302,96 312,182 Q248,136 160,140 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "ponytail":
        back_hair = f'<path d="M292,150 Q368,175 352,296 Q315,290 296,232 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}" stroke-linejoin="round"/>'
        front_hair = f'<path d="M84,180 Q112,86 206,88 Q296,90 314,182 Q256,128 190,142 Q132,132 84,180 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "afro":
        back_hair = f"""
        <circle cx="200" cy="148" r="142" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        """
        front_hair = f'<path d="M98,170 Q150,118 200,122 Q250,118 302,170 Q255,102 200,104 Q145,102 98,170 Z" fill="{c.hair_color}"/>'
    elif c.hair_style == "bald_beard":
        front_hair = f"""
        <path d="M110,262 Q122,334 200,336 Q278,334 290,262 Q262,296 200,296 Q138,296 110,262 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        <ellipse cx="165" cy="138" rx="34" ry="12" fill="#FFFFFF" opacity="0.25" transform="rotate(-18 165 138)"/>
        """
    elif c.hair_style == "hijab":
        back_hair = f'<path d="M58,210 Q58,64 200,64 Q342,64 342,210 L356,368 Q200,388 44,368 Z" fill="#0F766E" stroke="{INK}" stroke-width="{STROKE_W}"/>'
        front_hair = f'<path d="M84,195 Q116,102 200,102 Q284,102 316,195 Q275,134 200,136 Q125,134 84,195 Z" fill="#14B8A6" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "turban":
        front_hair = f"""
        <path d="M72,188 Q74,64 200,62 Q326,64 328,188 Q270,136 200,140 Q130,136 72,188 Z" fill="#1D4ED8" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <path d="M82,162 Q200,90 318,162" fill="none" stroke="#60A5FA" stroke-width="10" stroke-linecap="round"/>
        <path d="M96,126 Q200,66 304,126" fill="none" stroke="#93C5FD" stroke-width="8" stroke-linecap="round"/>
        """
    elif c.hair_style == "pompadour":
        front_hair = f'<path d="M84,180 Q92,58 232,68 Q322,76 312,184 Q256,118 164,132 Q118,136 84,180 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "long_straight":
        back_hair = f'<path d="M68,188 Q70,80 200,80 Q330,80 332,188 L338,370 Q282,360 278,300 L122,300 Q118,360 62,370 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
        front_hair = f'<path d="M86,184 Q122,94 208,96 Q284,96 314,184 Q264,128 190,138 Q128,132 86,184 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "buzzcut":
        front_hair = f'<path d="M92,166 Q116,96 200,96 Q284,96 308,166 Q262,126 200,126 Q138,126 92,166 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>'
    elif c.hair_style == "curly_bob":
        back_hair = f"""
        <circle cx="96" cy="240" r="44" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="304" cy="240" r="44" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="94" cy="180" r="46" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="306" cy="180" r="46" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        """
        front_hair = f'<path d="M90,174 Q142,88 200,92 Q258,88 310,174 Q260,132 200,138 Q140,132 90,174 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "twin_buns":
        back_hair = f"""
        <circle cx="98" cy="108" r="42" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <circle cx="302" cy="108" r="42" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>
        """
        front_hair = f'<path d="M88,180 Q132,96 200,96 Q268,96 312,180 Q258,136 200,146 Q142,136 88,180 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "slicked_back":
        front_hair = f'<path d="M84,186 Q96,86 200,82 Q304,86 316,186 Q278,118 200,124 Q122,118 84,186 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "dreadlocks":
        back_hair = f"""
        <rect x="66" y="160" width="28" height="175" rx="14" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        <rect x="92" y="180" width="26" height="165" rx="13" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        <rect x="306" y="160" width="28" height="175" rx="14" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        <rect x="282" y="180" width="26" height="165" rx="13" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        """
        front_hair = f'<path d="M82,174 Q128,82 200,84 Q272,82 318,174 Q264,126 200,132 Q136,126 82,174 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "side_braid":
        back_hair = f"""
        <circle cx="96" cy="252" r="22" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        <circle cx="92" cy="288" r="20" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        <circle cx="98" cy="322" r="18" fill="{c.hair_color}" stroke="{INK}" stroke-width="6"/>
        """
        front_hair = f'<path d="M86,184 Q122,90 218,92 Q296,94 314,182 Q264,124 196,138 Q132,130 86,184 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'
    elif c.hair_style == "mohawk_soft":
        front_hair = f'<path d="M138,142 Q156,52 206,56 Q256,52 268,142 Q226,118 178,124 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="{STROKE_W}"/>'

    accessory = ""
    if c.accessory == "glasses":
        accessory = f"""
        <circle cx="155" cy="216" r="32" fill="#FFFFFF" fill-opacity="0.18" stroke="{INK}" stroke-width="7"/>
        <circle cx="245" cy="216" r="32" fill="#FFFFFF" fill-opacity="0.18" stroke="{INK}" stroke-width="7"/>
        <line x1="187" y1="216" x2="213" y2="216" stroke="{INK}" stroke-width="7"/>
        """
    elif c.accessory == "goggles":
        accessory = f"""
        <rect x="115" y="132" width="76" height="44" rx="16" fill="#A7F3D0" fill-opacity="0.7" stroke="{INK}" stroke-width="7"/>
        <rect x="209" y="132" width="76" height="44" rx="16" fill="#A7F3D0" fill-opacity="0.7" stroke="{INK}" stroke-width="7"/>
        <line x1="191" y1="154" x2="209" y2="154" stroke="{INK}" stroke-width="8"/>
        """
    elif c.accessory == "mustache":
        accessory = f'<path d="M168,262 Q184,248 200,258 Q216,248 232,262 Q215,274 200,266 Q185,274 168,262 Z" fill="{c.hair_color}" stroke="{INK}" stroke-width="4"/>'
    elif c.accessory == "earrings":
        accessory = f'<circle cx="76" cy="248" r="10" fill="#FACC15" stroke="{INK}" stroke-width="5"/><circle cx="324" cy="248" r="10" fill="#FACC15" stroke="{INK}" stroke-width="5"/>'
    elif c.accessory == "beret":
        accessory = f'<ellipse cx="205" cy="108" rx="115" ry="38" transform="rotate(-10 205 108)" fill="#DC2626" stroke="{INK}" stroke-width="{STROKE_W}"/><line x1="205" y1="68" x2="212" y2="54" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>'
    elif c.accessory == "headset":
        accessory = f"""
        <path d="M76,204 Q76,72 200,72 Q324,72 324,204" fill="none" stroke="#334155" stroke-width="10" stroke-linecap="round"/>
        <rect x="54" y="188" width="28" height="58" rx="12" fill="#4F46E5" stroke="{INK}" stroke-width="6"/>
        <rect x="318" y="188" width="28" height="58" rx="12" fill="#4F46E5" stroke="{INK}" stroke-width="6"/>
        <path d="M324,236 Q302,282 232,282" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
        <circle cx="228" cy="282" r="8" fill="#4F46E5" stroke="{INK}" stroke-width="4"/>
        """
    elif c.accessory == "monocle":
        accessory = f"""
        <circle cx="245" cy="216" r="32" fill="#E0F2FE" fill-opacity="0.28" stroke="#FACC15" stroke-width="7"/>
        <path d="M277,224 Q298,274 282,324" fill="none" stroke="#FACC15" stroke-width="5" stroke-linecap="round"/>
        """
    elif c.accessory == "sunglasses":
        accessory = f"""
        <rect x="118" y="196" width="72" height="38" rx="12" fill="#0F172A" stroke="{INK}" stroke-width="6"/>
        <rect x="210" y="196" width="72" height="38" rx="12" fill="#0F172A" stroke="{INK}" stroke-width="6"/>
        <line x1="190" y1="210" x2="210" y2="210" stroke="{INK}" stroke-width="7"/>
        <line x1="130" y1="204" x2="152" y2="226" stroke="#38BDF8" stroke-width="4" opacity="0.65"/>
        <line x1="222" y1="204" x2="244" y2="226" stroke="#38BDF8" stroke-width="4" opacity="0.65"/>
        """
    elif c.accessory == "cap":
        accessory = f"""
        <path d="M84,158 Q96,68 200,68 Q304,68 316,158 Z" fill="#0F766E" stroke="{INK}" stroke-width="{STROKE_W}"/>
        <path d="M74,154 Q200,136 336,156 Q296,178 200,166 Q104,178 74,154 Z" fill="#115E59" stroke="{INK}" stroke-width="6"/>
        <circle cx="200" cy="116" r="10" fill="#FACC15" stroke="{INK}" stroke-width="4"/>
        """
    elif c.accessory == "scarf":
        accessory = f"""
        <path d="M112,302 Q200,342 288,302" fill="none" stroke="#F59E0B" stroke-width="34" stroke-linecap="round"/>
        <path d="M112,302 Q200,342 288,302" fill="none" stroke="{INK}" stroke-width="6" opacity="0.28"/>
        <rect x="230" y="318" width="38" height="62" rx="10" fill="#F59E0B" stroke="{INK}" stroke-width="6"/>
        """
    elif c.accessory == "headphones":
        accessory = f"""
        <path d="M70,210 Q72,62 200,62 Q328,62 330,210" fill="none" stroke="#F59E0B" stroke-width="14" stroke-linecap="round"/>
        <rect x="52" y="182" width="34" height="68" rx="14" fill="#F59E0B" stroke="{INK}" stroke-width="6"/>
        <rect x="314" y="182" width="34" height="68" rx="14" fill="#F59E0B" stroke="{INK}" stroke-width="6"/>
        """
    elif c.accessory == "stethoscope":
        accessory = f"""
        <path d="M132,304 Q200,368 268,304" fill="none" stroke="#334155" stroke-width="11" stroke-linecap="round"/>
        <circle cx="200" cy="348" r="18" fill="#CBD5E1" stroke="{INK}" stroke-width="6"/>
        <circle cx="200" cy="348" r="8" fill="#0891B2"/>
        """
    elif c.accessory == "badge":
        accessory = f'<circle cx="200" cy="112" r="14" fill="#FACC15" stroke="{INK}" stroke-width="5"/>'
    elif c.accessory == "necklace":
        accessory = f"""
        <path d="M136,312 Q200,352 264,312" fill="none" stroke="#FACC15" stroke-width="6"/>
        <circle cx="200" cy="332" r="11" fill="#FACC15" stroke="{INK}" stroke-width="4"/>
        """
    elif c.accessory == "bandana":
        accessory = f'<path d="M84,158 Q200,132 316,158 L314,182 Q200,158 86,182 Z" fill="#DC2626" stroke="{INK}" stroke-width="6"/>'
    elif c.accessory == "bowtie":
        accessory = f"""
        <polygon points="168,318 200,334 168,350" fill="#DC2626" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>
        <polygon points="232,318 200,334 232,350" fill="#DC2626" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>
        <circle cx="200" cy="334" r="9" fill="#991B1B" stroke="{INK}" stroke-width="4"/>
        """

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">
  {back_hair}
  <!-- Ears -->
  <circle cx="80" cy="218" r="22" fill="{c.skin_shadow}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <circle cx="320" cy="218" r="22" fill="{c.skin_shadow}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <!-- Round Head -->
  <circle cx="200" cy="212" r="118" fill="{c.skin}" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <!-- Soft Cheek Blush -->
  <ellipse cx="132" cy="246" rx="18" ry="10" fill="#FB7185" opacity="0.28"/>
  <ellipse cx="268" cy="246" rx="18" ry="10" fill="#FB7185" opacity="0.28"/>
  {front_hair}
  {accessory}
</svg>"""


def _expression_svg(expr: str) -> str:
    # Overlay aligned to 400x400 head canvas (eyes around y=216, x=155 & x=245; mouth around y=276)
    eyes = f"""
    <circle cx="155" cy="216" r="12" fill="{INK}"/>
    <circle cx="245" cy="216" r="12" fill="{INK}"/>
    <circle cx="159" cy="212" r="4" fill="#FFFFFF"/>
    <circle cx="249" cy="212" r="4" fill="#FFFFFF"/>
    """
    brows = f"""
    <path d="M133,188 Q155,180 175,188" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
    <path d="M225,188 Q245,180 267,188" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
    """
    mouth = f'<path d="M178,274 Q200,284 222,274" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    extras = ""

    if expr == "happy":
        brows = f"""
        <path d="M132,182 Q155,168 176,182" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M224,182 Q245,168 268,182" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        mouth = f'<path d="M168,266 Q200,305 232,266 Z" fill="#FFFFFF" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
    elif expr == "thinking":
        brows = f"""
        <path d="M132,190 Q155,185 175,190" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M225,176 Q245,164 268,176" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="160" cy="212" r="12" fill="{INK}"/>
        <circle cx="250" cy="212" r="12" fill="{INK}"/>
        <circle cx="163" cy="208" r="4" fill="#FFFFFF"/>
        <circle cx="253" cy="208" r="4" fill="#FFFFFF"/>
        """
        mouth = f'<line x1="182" y1="278" x2="218" y2="274" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    elif expr == "surprised":
        brows = f"""
        <path d="M132,174 Q155,156 176,174" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M224,174 Q245,156 268,174" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="216" r="16" fill="#FFFFFF" stroke="{INK}" stroke-width="6"/>
        <circle cx="245" cy="216" r="16" fill="#FFFFFF" stroke="{INK}" stroke-width="6"/>
        <circle cx="155" cy="216" r="8" fill="{INK}"/>
        <circle cx="245" cy="216" r="8" fill="{INK}"/>
        """
        mouth = f'<ellipse cx="200" cy="280" rx="16" ry="20" fill="#DC2626" stroke="{INK}" stroke-width="7"/>'
    elif expr == "determined":
        brows = f"""
        <line x1="132" y1="178" x2="176" y2="194" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        <line x1="268" y1="178" x2="224" y2="194" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        """
        mouth = f'<path d="M174,278 Q200,268 226,278" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    elif expr == "worried":
        brows = f"""
        <line x1="132" y1="194" x2="176" y2="176" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <line x1="268" y1="194" x2="224" y2="176" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        mouth = f'<path d="M174,284 Q200,264 226,284" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    elif expr == "excited":
        brows = f"""
        <path d="M128,176 Q155,156 178,174" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M222,174 Q245,156 272,176" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="214" r="15" fill="{INK}"/>
        <circle cx="245" cy="214" r="15" fill="{INK}"/>
        <polygon points="155,202 159,211 168,214 159,217 155,226 151,217 142,214 151,211" fill="#FDE047"/>
        <polygon points="245,202 249,211 258,214 249,217 245,226 241,217 232,214 241,211" fill="#FDE047"/>
        """
        mouth = f'<path d="M162,262 Q200,316 238,262 Z" fill="#EF4444" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
        extras = '<ellipse cx="122" cy="248" rx="18" ry="11" fill="#FB7185" opacity="0.5"/><ellipse cx="278" cy="248" rx="18" ry="11" fill="#FB7185" opacity="0.5"/>'
    elif expr == "skeptical":
        brows = f"""
        <line x1="130" y1="188" x2="176" y2="188" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        <path d="M222,178 Q248,154 272,174" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        """
        eyes = f"""
        <path d="M140,214 Q155,214 170,214 Q168,228 155,228 Q142,228 140,214 Z" fill="{INK}"/>
        <circle cx="245" cy="214" r="11" fill="{INK}"/>
        <circle cx="248" cy="210" r="3.5" fill="#FFFFFF"/>
        """
        mouth = f'<path d="M178,278 Q208,280 226,268" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    elif expr == "confident":
        brows = f"""
        <path d="M132,184 Q156,174 178,186" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M222,186 Q244,174 268,184" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <path d="M142,216 Q155,204 168,216" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <circle cx="245" cy="216" r="12" fill="{INK}"/>
        <circle cx="249" cy="212" r="4" fill="#FFFFFF"/>
        """
        mouth = f'<path d="M172,272 Q204,294 234,264" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    elif expr == "shocked":
        brows = f"""
        <path d="M128,162 Q155,140 178,162" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        <path d="M222,162 Q245,140 272,162" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="216" r="20" fill="#FFFFFF" stroke="{INK}" stroke-width="7"/>
        <circle cx="245" cy="216" r="20" fill="#FFFFFF" stroke="{INK}" stroke-width="7"/>
        <circle cx="155" cy="216" r="5" fill="{INK}"/>
        <circle cx="245" cy="216" r="5" fill="{INK}"/>
        """
        mouth = f'<ellipse cx="200" cy="284" rx="22" ry="26" fill="#0F172A" stroke="{INK}" stroke-width="7"/>'
        extras = f'<path d="M294,168 Q308,194 294,206 Q280,194 294,168 Z" fill="#38BDF8" stroke="{INK}" stroke-width="4"/>'
    elif expr == "sad":
        brows = f"""
        <line x1="130" y1="192" x2="176" y2="174" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <line x1="270" y1="192" x2="224" y2="174" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="220" r="12" fill="{INK}"/>
        <circle cx="245" cy="220" r="12" fill="{INK}"/>
        <circle cx="152" cy="215" r="4" fill="#FFFFFF"/>
        <circle cx="242" cy="215" r="4" fill="#FFFFFF"/>
        """
        mouth = f'<path d="M174,288 Q200,262 226,288" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
        extras = '<path d="M142,236 Q148,256 142,262 Q136,256 142,236 Z" fill="#38BDF8"/>'
    elif expr == "angry":
        brows = f"""
        <line x1="128" y1="170" x2="178" y2="196" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>
        <line x1="272" y1="170" x2="222" y2="196" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="218" r="11" fill="{INK}"/>
        <circle cx="245" cy="218" r="11" fill="{INK}"/>
        <line x1="138" y1="208" x2="174" y2="216" stroke="{INK}" stroke-width="6"/>
        <line x1="262" y1="208" x2="226" y2="216" stroke="{INK}" stroke-width="6"/>
        """
        mouth = f'<rect x="174" y="268" width="52" height="22" rx="8" fill="#FFFFFF" stroke="{INK}" stroke-width="7"/><line x1="174" y1="279" x2="226" y2="279" stroke="{INK}" stroke-width="4"/>'
        extras = '<path d="M276,142 L286,154 M296,142 L286,154 M276,166 L286,154 M296,166 L286,154" stroke="#EF4444" stroke-width="6" stroke-linecap="round"/>'
    elif expr == "confused":
        brows = f"""
        <path d="M130,192 Q154,174 176,184" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <line x1="224" y1="176" x2="268" y2="188" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="214" r="14" fill="#FFFFFF" stroke="{INK}" stroke-width="5"/>
        <circle cx="155" cy="212" r="6" fill="{INK}"/>
        <circle cx="245" cy="218" r="11" fill="#FFFFFF" stroke="{INK}" stroke-width="5"/>
        <circle cx="247" cy="220" r="5" fill="{INK}"/>
        """
        mouth = f'<path d="M170,278 Q182,268 194,278 T218,278 T232,272" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
        extras = '<text x="292" y="168" font-family="Arial, sans-serif" font-size="44" font-weight="bold" fill="#7C3AED">?</text>'
    elif expr == "proud":
        brows = f"""
        <path d="M130,178 Q155,164 178,178" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M222,178 Q245,164 270,178" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <path d="M138,218 Q155,200 172,218" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        <path d="M228,218 Q245,200 262,218" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        """
        mouth = f'<path d="M166,268 Q200,308 234,268 Z" fill="#FFFFFF" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>'
    elif expr == "laughing":
        brows = f"""
        <path d="M128,176 Q155,162 178,176" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M222,176 Q245,162 272,176" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <polyline points="138,206 162,216 138,226" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
        <polyline points="262,206 238,216 262,226" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
        """
        mouth = f'<path d="M158,260 Q200,322 242,260 Z" fill="#DC2626" stroke="{INK}" stroke-width="7" stroke-linejoin="round"/><path d="M166,260 Q200,278 234,260 Z" fill="#FFFFFF"/>'
        extras = '<ellipse cx="116" cy="226" rx="10" ry="6" transform="rotate(-25 116 226)" fill="#38BDF8"/><ellipse cx="284" cy="226" rx="10" ry="6" transform="rotate(25 284 226)" fill="#38BDF8"/>'
    elif expr == "focused":
        brows = f"""
        <line x1="130" y1="186" x2="178" y2="192" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        <line x1="270" y1="186" x2="222" y2="192" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
        """
        eyes = f"""
        <rect x="139" y="210" width="32" height="14" rx="7" fill="{INK}"/>
        <rect x="229" y="210" width="32" height="14" rx="7" fill="{INK}"/>
        <circle cx="159" cy="214" r="3" fill="#FFFFFF"/>
        <circle cx="249" cy="214" r="3" fill="#FFFFFF"/>
        """
        mouth = f'<line x1="184" y1="276" x2="216" y2="276" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
    elif expr == "inspired":
        brows = f"""
        <path d="M130,174 Q155,158 178,176" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M222,176 Q245,158 270,174" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="155" cy="214" r="16" fill="{INK}"/>
        <circle cx="245" cy="214" r="16" fill="{INK}"/>
        <circle cx="161" cy="208" r="6" fill="#FFFFFF"/>
        <circle cx="251" cy="208" r="6" fill="#FFFFFF"/>
        <circle cx="149" cy="220" r="3" fill="#FDE047"/>
        <circle cx="239" cy="220" r="3" fill="#FDE047"/>
        """
        mouth = f'<path d="M174,270 Q200,296 226,270" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
        extras = '<polygon points="292,150 296,162 308,166 296,170 292,182 288,170 276,166 288,162" fill="#FACC15"/>'
    elif expr == "curious":
        brows = f"""
        <path d="M132,178 Q155,164 176,178" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        <path d="M224,186 Q245,176 268,186" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
        """
        eyes = f"""
        <circle cx="159" cy="212" r="13" fill="{INK}"/>
        <circle cx="249" cy="212" r="13" fill="{INK}"/>
        <circle cx="163" cy="207" r="4.5" fill="#FFFFFF"/>
        <circle cx="253" cy="207" r="4.5" fill="#FFFFFF"/>
        """
        mouth = f'<circle cx="200" cy="276" r="10" fill="#FB7185" stroke="{INK}" stroke-width="6"/>'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">
  {brows}
  {eyes}
  {mouth}
  {extras}
</svg>"""


def _background_svg(bg: dict[str, Any]) -> str:
    motif = bg["motif"]
    accent = bg["accent"]
    wall = bg["wall"]
    floor = bg["floor"]
    sky_top = bg["sky_top"]
    sky_bot = bg["sky_bot"]

    extra = ""
    if motif == "office":
        extra = f"""
        <rect x="110" y="340" width="860" height="580" rx="28" fill="#E0F2FE" stroke="{INK}" stroke-width="10"/>
        <line x1="540" y1="340" x2="540" y2="920" stroke="{INK}" stroke-width="10"/>
        <line x1="110" y1="630" x2="970" y2="630" stroke="{INK}" stroke-width="10"/>
        <rect x="180" y="1060" width="720" height="44" rx="14" fill="#B45309" stroke="{INK}" stroke-width="8"/>
        <rect x="830" y="920" width="90" height="140" rx="18" fill="#10B981" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "boardroom":
        extra = f"""
        <rect x="140" y="360" width="800" height="460" rx="20" fill="#0F172A" stroke="#475569" stroke-width="10"/>
        <polyline points="210,720 380,620 530,660 720,490 870,430" fill="none" stroke="{accent}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
        <ellipse cx="540" cy="1260" rx="440" ry="110" fill="#475569" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "garage":
        extra = f"""
        <rect x="80" y="330" width="920" height="340" rx="16" fill="#FDE68A" stroke="{INK}" stroke-width="8"/>
        <line x1="80" y1="440" x2="1000" y2="440" stroke="{INK}" stroke-width="6" opacity="0.35"/>
        <line x1="80" y1="550" x2="1000" y2="550" stroke="{INK}" stroke-width="6" opacity="0.35"/>
        <rect x="120" y="920" width="840" height="180" rx="16" fill="#92400E" stroke="{INK}" stroke-width="8"/>
        <polygon points="540,220 440,340 640,340" fill="#F59E0B" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "factory":
        extra = f"""
        <polygon points="80,980 80,520 260,640 260,520 440,640 440,520 620,640 620,980" fill="#CBD5E1" stroke="{INK}" stroke-width="8"/>
        <rect x="740" y="340" width="120" height="640" rx="12" fill="#64748B" stroke="{INK}" stroke-width="8"/>
        <circle cx="300" cy="860" r="88" fill="{accent}" stroke="{INK}" stroke-width="8"/>
        <circle cx="300" cy="860" r="34" fill="#F1F5F9" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "city_day":
        extra = f"""
        <circle cx="840" cy="340" r="95" fill="#FDE047" stroke="{INK}" stroke-width="8"/>
        <rect x="70" y="640" width="190" height="620" fill="#94A3B8" stroke="{INK}" stroke-width="8"/>
        <rect x="240" y="480" width="220" height="780" fill="#64748B" stroke="{INK}" stroke-width="8"/>
        <rect x="440" y="570" width="210" height="690" fill="#475569" stroke="{INK}" stroke-width="8"/>
        <rect x="630" y="420" width="230" height="840" fill="#0284C7" stroke="{INK}" stroke-width="8"/>
        <rect x="840" y="690" width="180" height="570" fill="#64748B" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "city_night":
        extra = f"""
        <circle cx="220" cy="340" r="68" fill="#FEF08A"/>
        <rect x="70" y="620" width="190" height="640" fill="#1E293B" stroke="#0F172A" stroke-width="8"/>
        <rect x="250" y="460" width="230" height="800" fill="#334155" stroke="#0F172A" stroke-width="8"/>
        <rect x="470" y="540" width="200" height="720" fill="#1E293B" stroke="#0F172A" stroke-width="8"/>
        <rect x="650" y="400" width="240" height="860" fill="#312E81" stroke="#0F172A" stroke-width="8"/>
        <rect x="300" y="540" width="38" height="38" fill="{accent}"/>
        <rect x="370" y="540" width="38" height="38" fill="{accent}"/>
        <rect x="700" y="480" width="38" height="38" fill="{accent}"/>
        <rect x="780" y="600" width="38" height="38" fill="{accent}"/>
        """
    elif motif == "vault":
        extra = f"""
        <rect x="90" y="280" width="110" height="960" fill="#E2E8F0" stroke="{INK}" stroke-width="8"/>
        <rect x="880" y="280" width="110" height="960" fill="#E2E8F0" stroke="{INK}" stroke-width="8"/>
        <circle cx="540" cy="740" r="240" fill="#94A3B8" stroke="{INK}" stroke-width="10"/>
        <circle cx="540" cy="740" r="185" fill="#CBD5E1" stroke="{INK}" stroke-width="8"/>
        <circle cx="540" cy="740" r="55" fill="{accent}" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "exchange":
        extra = f"""
        <rect x="90" y="340" width="900" height="480" rx="20" fill="#0F172A" stroke="#475569" stroke-width="10"/>
        <rect x="170" y="620" width="75" height="140" fill="#EF4444"/>
        <rect x="285" y="540" width="75" height="220" fill="#10B981"/>
        <rect x="400" y="590" width="75" height="170" fill="#10B981"/>
        <rect x="515" y="480" width="75" height="280" fill="#10B981"/>
        <rect x="630" y="520" width="75" height="240" fill="#EF4444"/>
        <rect x="745" y="410" width="75" height="350" fill="#10B981"/>
        """
    elif motif == "library":
        extra = f"""
        <rect x="90" y="320" width="900" height="900" rx="16" fill="#78350F" stroke="{INK}" stroke-width="10"/>
        <rect x="130" y="370" width="820" height="200" fill="#451A03"/>
        <rect x="130" y="630" width="820" height="200" fill="#451A03"/>
        <rect x="130" y="890" width="820" height="200" fill="#451A03"/>
        <rect x="160" y="410" width="55" height="160" fill="#DC2626" stroke="{INK}" stroke-width="5"/>
        <rect x="220" y="430" width="60" height="140" fill="#2563EB" stroke="{INK}" stroke-width="5"/>
        <rect x="285" y="400" width="50" height="170" fill="#F59E0B" stroke="{INK}" stroke-width="5"/>
        <rect x="520" y="670" width="60" height="160" fill="#10B981" stroke="{INK}" stroke-width="5"/>
        <rect x="585" y="660" width="55" height="170" fill="#7C3AED" stroke="{INK}" stroke-width="5"/>
        """
    elif motif == "lecture":
        extra = f"""
        <rect x="110" y="360" width="860" height="500" rx="18" fill="#14532D" stroke="#92400E" stroke-width="16"/>
        <line x1="200" y1="500" x2="540" y2="500" stroke="#DCFCE7" stroke-width="10" stroke-linecap="round" opacity="0.6"/>
        <line x1="200" y1="580" x2="720" y2="580" stroke="#DCFCE7" stroke-width="10" stroke-linecap="round" opacity="0.45"/>
        <circle cx="770" cy="630" r="85" fill="none" stroke="#FDE047" stroke-width="8" opacity="0.7"/>
        """
    elif motif == "lab":
        extra = f"""
        <rect x="130" y="360" width="820" height="60" rx="12" fill="#99F6E4" stroke="{INK}" stroke-width="8"/>
        <polygon points="310,680 240,860 380,860" fill="#38BDF8" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <rect x="290" y="600" width="40" height="80" fill="#E0F2FE" stroke="{INK}" stroke-width="8"/>
        <rect x="650" y="640" width="180" height="220" rx="18" fill="#0F172A" stroke="{INK}" stroke-width="8"/>
        <polyline points="680,760 715,720 750,780 795,690" fill="none" stroke="#10B981" stroke-width="8" stroke-linecap="round"/>
        """
    elif motif == "server":
        extra = f"""
        <rect x="120" y="340" width="240" height="880" rx="16" fill="#1F2937" stroke="#374151" stroke-width="8"/>
        <rect x="420" y="340" width="240" height="880" rx="16" fill="#1F2937" stroke="#374151" stroke-width="8"/>
        <rect x="720" y="340" width="240" height="880" rx="16" fill="#1F2937" stroke="#374151" stroke-width="8"/>
        <circle cx="170" cy="430" r="12" fill="{accent}"/><circle cx="220" cy="430" r="12" fill="#10B981"/>
        <circle cx="470" cy="530" r="12" fill="{accent}"/><circle cx="520" cy="530" r="12" fill="#10B981"/>
        <circle cx="770" cy="630" r="12" fill="{accent}"/><circle cx="820" cy="630" r="12" fill="#F59E0B"/>
        """
    elif motif == "cafe":
        extra = f"""
        <line x1="300" y1="0" x2="300" y2="330" stroke="{INK}" stroke-width="8"/>
        <polygon points="300,330 220,420 380,420" fill="#F59E0B" stroke="{INK}" stroke-width="8"/>
        <line x1="780" y1="0" x2="780" y2="330" stroke="{INK}" stroke-width="8"/>
        <polygon points="780,330 700,420 860,420" fill="#F59E0B" stroke="{INK}" stroke-width="8"/>
        <rect x="260" y="520" width="560" height="320" rx="16" fill="#292524" stroke="#78350F" stroke-width="12"/>
        """
    elif motif == "harbor":
        extra = f"""
        <rect x="0" y="960" width="1080" height="320" fill="#0369A1"/>
        <polygon points="240,960 760,960 690,1110 310,1110" fill="#DC2626" stroke="{INK}" stroke-width="8"/>
        <rect x="340" y="830" width="130" height="130" fill="#F59E0B" stroke="{INK}" stroke-width="8"/>
        <rect x="490" y="830" width="130" height="130" fill="#10B981" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "railroad":
        extra = f"""
        <path d="M160,1240 L160,520 Q540,220 920,520 L920,1240" fill="none" stroke="#991B1B" stroke-width="32"/>
        <line x1="280" y1="1260" x2="460" y2="820" stroke="{INK}" stroke-width="14"/>
        <line x1="800" y1="1260" x2="620" y2="820" stroke="{INK}" stroke-width="14"/>
        """
    elif motif == "space":
        extra = f"""
        <circle cx="190" cy="300" r="6" fill="#FFFFFF"/><circle cx="820" cy="240" r="8" fill="#FFFFFF"/>
        <circle cx="640" cy="400" r="5" fill="#FFFFFF"/><circle cx="380" cy="460" r="7" fill="#FFFFFF"/>
        <rect x="220" y="420" width="100" height="820" fill="#475569" stroke="{INK}" stroke-width="8"/>
        <polygon points="540,340 470,540 610,540" fill="#F8FAFC" stroke="{INK}" stroke-width="8"/>
        <rect x="470" y="540" width="140" height="440" fill="#E2E8F0" stroke="{INK}" stroke-width="8"/>
        <polygon points="470,980 610,980 650,1140 430,1140" fill="{accent}"/>
        """
    elif motif == "court":
        extra = f"""
        <rect x="130" y="340" width="820" height="620" rx="18" fill="#92400E" stroke="{INK}" stroke-width="10"/>
        <line x1="540" y1="440" x2="540" y2="740" stroke="#FACC15" stroke-width="14" stroke-linecap="round"/>
        <line x1="360" y1="510" x2="720" y2="510" stroke="#FACC15" stroke-width="14" stroke-linecap="round"/>
        <polygon points="360,510 300,640 420,640" fill="none" stroke="#FACC15" stroke-width="10"/>
        <polygon points="720,510 660,640 780,640" fill="none" stroke="#FACC15" stroke-width="10"/>
        """
    elif motif == "timeline":
        extra = f"""
        <circle cx="540" cy="680" r="360" fill="{accent}" opacity="0.08"/>
        <circle cx="540" cy="680" r="240" fill="{accent}" opacity="0.10"/>
        <line x1="120" y1="1120" x2="960" y2="1120" stroke="{accent}" stroke-width="10" stroke-linecap="round" opacity="0.4"/>
        """
    # 18 New richly illustrated backgrounds
    elif motif == "hospital":
        extra = f"""
        <rect x="120" y="340" width="840" height="580" rx="26" fill="#FFFFFF" stroke="#0891B2" stroke-width="10"/>
        <rect x="498" y="470" width="84" height="260" rx="16" fill="#06B6D4"/>
        <rect x="410" y="558" width="260" height="84" rx="16" fill="#06B6D4"/>
        <rect x="180" y="990" width="260" height="250" rx="18" fill="#E0F2FE" stroke="{INK}" stroke-width="8"/>
        <rect x="640" y="990" width="260" height="250" rx="18" fill="#CFFAFE" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "airport":
        extra = f"""
        <polygon points="0,420 1080,260 1080,820 0,880" fill="#E0F2FE" stroke="{INK}" stroke-width="8"/>
        <line x1="270" y1="380" x2="270" y2="865" stroke="#94A3B8" stroke-width="8"/>
        <line x1="540" y1="340" x2="540" y2="850" stroke="#94A3B8" stroke-width="8"/>
        <line x1="810" y1="300" x2="810" y2="835" stroke="#94A3B8" stroke-width="8"/>
        <polygon points="340,620 740,510 780,538 420,658" fill="#FFFFFF" stroke="{INK}" stroke-width="8"/>
        <polygon points="480,582 540,468 595,550" fill="{accent}" stroke="{INK}" stroke-width="6"/>
        """
    elif motif == "stage":
        extra = f"""
        <polygon points="240,0 80,1240 440,1240" fill="#FDE047" opacity="0.14"/>
        <polygon points="840,0 640,1240 1000,1240" fill="#38BDF8" opacity="0.14"/>
        <rect x="140" y="340" width="800" height="440" rx="22" fill="#0F172A" stroke="{accent}" stroke-width="10"/>
        <circle cx="540" cy="560" r="110" fill="{accent}" opacity="0.28"/>
        <polygon points="500,500 500,620 605,560" fill="#F8FAFC"/>
        <rect x="80" y="1140" width="920" height="100" rx="18" fill="#312E81" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "street":
        extra = f"""
        <circle cx="860" cy="300" r="78" fill="#FDE047" stroke="{INK}" stroke-width="7"/>
        <rect x="80" y="640" width="260" height="600" rx="10" fill="#FED7AA" stroke="{INK}" stroke-width="8"/>
        <rect x="380" y="540" width="320" height="700" rx="10" fill="#BFDBFE" stroke="{INK}" stroke-width="8"/>
        <rect x="740" y="680" width="260" height="560" rx="10" fill="#FDE68A" stroke="{INK}" stroke-width="8"/>
        <polygon points="64,640 356,640 330,720 90,720" fill="{accent}" stroke="{INK}" stroke-width="7"/>
        <circle cx="140" cy="1090" r="76" fill="#22C55E" stroke="{INK}" stroke-width="7"/>
        <rect x="128" y="1140" width="24" height="100" fill="#78350F"/>
        """
    elif motif == "solar":
        extra = f"""
        <circle cx="820" cy="320" r="98" fill="#FDE047" stroke="#F59E0B" stroke-width="10"/>
        <polygon points="100,1180 280,900 560,900 420,1180" fill="#1E3A8A" stroke="{INK}" stroke-width="8"/>
        <polygon points="520,1180 680,900 960,900 840,1180" fill="#1D4ED8" stroke="{INK}" stroke-width="8"/>
        <line x1="190" y1="1040" x2="490" y2="1040" stroke="#93C5FD" stroke-width="6"/>
        <line x1="600" y1="1040" x2="900" y2="1040" stroke="#93C5FD" stroke-width="6"/>
        <line x1="290" y1="420" x2="290" y2="900" stroke="#F8FAFC" stroke-width="14"/>
        <line x1="290" y1="420" x2="180" y2="330" stroke="#F8FAFC" stroke-width="12" stroke-linecap="round"/>
        <line x1="290" y1="420" x2="410" y2="360" stroke="#F8FAFC" stroke-width="12" stroke-linecap="round"/>
        <line x1="290" y1="420" x2="260" y2="560" stroke="#F8FAFC" stroke-width="12" stroke-linecap="round"/>
        """
    elif motif == "construction":
        extra = f"""
        <rect x="190" y="280" width="70" height="960" fill="{accent}" stroke="{INK}" stroke-width="8"/>
        <rect x="120" y="340" width="840" height="58" rx="8" fill="{accent}" stroke="{INK}" stroke-width="8"/>
        <line x1="780" y1="398" x2="780" y2="740" stroke="{INK}" stroke-width="10"/>
        <rect x="660" y="740" width="240" height="96" rx="8" fill="#475569" stroke="{INK}" stroke-width="8"/>
        <rect x="360" y="680" width="280" height="560" fill="#CBD5E1" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "desert":
        extra = f"""
        <circle cx="540" cy="400" r="145" fill="#FEF08A" opacity="0.9"/>
        <polygon points="120,1040 360,640 600,1040" fill="#B45309" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <polygon points="480,1040 740,560 1000,1040" fill="#D97706" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <path d="M0,1120 Q280,980 560,1120 T1080,1060 L1080,1260 L0,1260 Z" fill="#F59E0B"/>
        """
    elif motif == "newsroom":
        extra = f"""
        <rect x="110" y="340" width="860" height="480" rx="20" fill="#1E293B" stroke="#38BDF8" stroke-width="10"/>
        <circle cx="540" cy="580" r="160" fill="none" stroke="#38BDF8" stroke-width="8" opacity="0.65"/>
        <ellipse cx="540" cy="580" rx="80" ry="160" fill="none" stroke="#38BDF8" stroke-width="6" opacity="0.65"/>
        <line x1="380" y1="580" x2="700" y2="580" stroke="#38BDF8" stroke-width="6" opacity="0.65"/>
        <rect x="110" y="860" width="240" height="66" rx="14" fill="{accent}"/>
        <path d="M120,1240 Q540,1040 960,1240" fill="#1E3A8A" stroke="#38BDF8" stroke-width="10"/>
        """
    elif motif == "museum":
        extra = f"""
        <rect x="130" y="420" width="260" height="360" rx="12" fill="#FEF3C7" stroke="#92400E" stroke-width="14"/>
        <circle cx="260" cy="600" r="68" fill="{accent}" opacity="0.7"/>
        <rect x="690" y="420" width="260" height="360" rx="12" fill="#DBEAFE" stroke="#92400E" stroke-width="14"/>
        <polygon points="750,700 820,510 890,700" fill="#0D9488"/>
        <rect x="460" y="960" width="160" height="280" rx="10" fill="#E7E5E4" stroke="{INK}" stroke-width="8"/>
        <circle cx="540" cy="900" r="62" fill="#FACC15" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "market":
        extra = f"""
        <rect x="70" y="380" width="220" height="860" rx="12" fill="#E2E8F0" stroke="{INK}" stroke-width="8"/>
        <rect x="790" y="380" width="220" height="860" rx="12" fill="#E2E8F0" stroke="{INK}" stroke-width="8"/>
        <rect x="95" y="440" width="170" height="90" rx="8" fill="#EF4444"/>
        <rect x="95" y="610" width="170" height="90" rx="8" fill="#F59E0B"/>
        <rect x="95" y="780" width="170" height="90" rx="8" fill="{accent}"/>
        <rect x="815" y="440" width="170" height="90" rx="8" fill="#3B82F6"/>
        <rect x="815" y="610" width="170" height="90" rx="8" fill="#A855F7"/>
        <rect x="815" y="780" width="170" height="90" rx="8" fill="#F97316"/>
        """
    elif motif == "farm":
        extra = f"""
        <circle cx="840" cy="290" r="82" fill="#FDE047" stroke="{INK}" stroke-width="7"/>
        <path d="M0,980 Q320,820 640,980 T1080,920 L1080,1260 L0,1260 Z" fill="#84CC16" stroke="{INK}" stroke-width="6"/>
        <polygon points="180,720 340,560 500,720 500,980 180,980" fill="{accent}" stroke="{INK}" stroke-width="8"/>
        <rect x="285" y="810" width="110" height="170" fill="#FEF3C7" stroke="{INK}" stroke-width="6"/>
        <rect x="520" y="540" width="110" height="440" rx="48" fill="#CBD5E1" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "ocean":
        extra = f"""
        <circle cx="180" cy="420" r="24" fill="#BAE6FD" opacity="0.35"/>
        <circle cx="240" cy="640" r="16" fill="#BAE6FD" opacity="0.45"/>
        <circle cx="820" cy="520" r="28" fill="#BAE6FD" opacity="0.3"/>
        <ellipse cx="540" cy="760" rx="220" ry="110" fill="#FACC15" stroke="{INK}" stroke-width="10"/>
        <circle cx="480" cy="760" r="32" fill="#BAE6FD" stroke="{INK}" stroke-width="8"/>
        <circle cx="585" cy="760" r="32" fill="#BAE6FD" stroke="{INK}" stroke-width="8"/>
        <rect x="515" y="610" width="52" height="58" rx="10" fill="#FACC15" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "mountain":
        extra = f"""
        <polygon points="40,1240 420,440 800,1240" fill="#475569" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <polygon points="315,660 420,440 525,660 470,620 420,670 370,620" fill="#F8FAFC"/>
        <polygon points="360,1240 720,560 1060,1240" fill="#64748B" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <polygon points="635,720 720,560 805,720 760,690 720,730 680,690" fill="#F8FAFC"/>
        <line x1="420" y1="440" x2="420" y2="320" stroke="{INK}" stroke-width="8"/>
        <polygon points="420,320 510,350 420,382" fill="#EF4444" stroke="{INK}" stroke-width="5"/>
        """
    elif motif == "press":
        extra = f"""
        <rect x="130" y="380" width="820" height="520" rx="20" fill="#E7E5E4" stroke="{INK}" stroke-width="10"/>
        <circle cx="330" cy="640" r="115" fill="#44403C" stroke="{INK}" stroke-width="10"/>
        <circle cx="620" cy="640" r="115" fill="#57534E" stroke="{INK}" stroke-width="10"/>
        <rect x="200" y="960" width="680" height="240" rx="14" fill="#FEF3C7" stroke="{INK}" stroke-width="8"/>
        <line x1="250" y1="1030" x2="830" y2="1030" stroke="{INK}" stroke-width="12"/>
        <line x1="250" y1="1095" x2="720" y2="1095" stroke="#78716C" stroke-width="10"/>
        """
    elif motif == "metro":
        extra = f"""
        <path d="M80,1240 L80,520 Q540,180 1000,520 L1000,1240" fill="#334155" stroke="{INK}" stroke-width="12"/>
        <rect x="160" y="640" width="760" height="440" rx="44" fill="#E2E8F0" stroke="{INK}" stroke-width="10"/>
        <rect x="220" y="720" width="180" height="170" rx="18" fill="#38BDF8" stroke="{INK}" stroke-width="7"/>
        <rect x="450" y="720" width="180" height="170" rx="18" fill="#38BDF8" stroke="{INK}" stroke-width="7"/>
        <rect x="680" y="720" width="180" height="170" rx="18" fill="#38BDF8" stroke="{INK}" stroke-width="7"/>
        <rect x="160" y="950" width="760" height="44" fill="{accent}"/>
        """
    elif motif == "stadium":
        extra = f"""
        <path d="M40,940 Q540,420 1040,940 L1040,1240 L40,1240 Z" fill="#1E293B" stroke="{INK}" stroke-width="8"/>
        <rect x="160" y="280" width="80" height="220" fill="#475569"/>
        <rect x="840" y="280" width="80" height="220" fill="#475569"/>
        <circle cx="200" cy="280" r="54" fill="#FEF08A" opacity="0.85"/>
        <circle cx="880" cy="280" r="54" fill="#FEF08A" opacity="0.85"/>
        <ellipse cx="540" cy="1180" rx="500" ry="120" fill="{accent}" opacity="0.45"/>
        """
    elif motif == "kitchen":
        extra = f"""
        <rect x="100" y="340" width="880" height="520" rx="18" fill="#FFFFFF" stroke="{INK}" stroke-width="8"/>
        <line x1="100" y1="510" x2="980" y2="510" stroke="#E2E8F0" stroke-width="8"/>
        <line x1="100" y1="680" x2="980" y2="680" stroke="#E2E8F0" stroke-width="8"/>
        <rect x="180" y="420" width="220" height="24" rx="10" fill="{accent}" stroke="{INK}" stroke-width="6"/>
        <rect x="680" y="420" width="220" height="24" rx="10" fill="{accent}" stroke="{INK}" stroke-width="6"/>
        <rect x="100" y="960" width="880" height="280" rx="16" fill="#FDE68A" stroke="{INK}" stroke-width="8"/>
        """
    elif motif == "quantum":
        extra = f"""
        <ellipse cx="540" cy="680" rx="340" ry="120" fill="none" stroke="{accent}" stroke-width="10" opacity="0.7" transform="rotate(24 540 680)"/>
        <ellipse cx="540" cy="680" rx="340" ry="120" fill="none" stroke="#38BDF8" stroke-width="10" opacity="0.7" transform="rotate(-24 540 680)"/>
        <ellipse cx="540" cy="680" rx="340" ry="120" fill="none" stroke="#22D3EE" stroke-width="10" opacity="0.55" transform="rotate(90 540 680)"/>
        <circle cx="540" cy="680" r="64" fill="{accent}" stroke="#F8FAFC" stroke-width="8"/>
        <circle cx="240" cy="540" r="18" fill="#38BDF8"/>
        <circle cx="840" cy="820" r="18" fill="#22D3EE"/>
        """

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920">
  <defs>
    <linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{sky_top}"/>
      <stop offset="65%" stop-color="{sky_bot}"/>
      <stop offset="100%" stop-color="{wall}"/>
    </linearGradient>
  </defs>
  <rect width="1080" height="1920" fill="url(#bgGrad)"/>
  {extra}
  <!-- Ground / Floor Band -->
  <rect x="0" y="1240" width="1080" height="680" fill="{floor}"/>
  <line x1="0" y1="1240" x2="1080" y2="1240" stroke="{INK}" stroke-width="8" opacity="0.25"/>
</svg>"""


def _prop_svg(prop_id: str) -> str:
    body = ""
    if prop_id == "lightbulb":
        body = f"""
        <circle cx="150" cy="125" r="68" fill="#FDE047" stroke="{INK}" stroke-width="10"/>
        <rect x="122" y="185" width="56" height="44" rx="10" fill="#94A3B8" stroke="{INK}" stroke-width="10"/>
        <line x1="150" y1="20" x2="150" y2="42" stroke="#F59E0B" stroke-width="10" stroke-linecap="round"/>
        <line x1="45" y1="125" x2="67" y2="125" stroke="#F59E0B" stroke-width="10" stroke-linecap="round"/>
        <line x1="233" y1="125" x2="255" y2="125" stroke="#F59E0B" stroke-width="10" stroke-linecap="round"/>
        """
    elif prop_id == "rocket":
        body = f"""
        <path d="M150,30 Q210,95 198,210 L102,210 Q90,95 150,30 Z" fill="#F8FAFC" stroke="{INK}" stroke-width="10"/>
        <circle cx="150" cy="120" r="24" fill="#38BDF8" stroke="{INK}" stroke-width="8"/>
        <polygon points="102,165 65,220 104,210" fill="#EF4444" stroke="{INK}" stroke-width="8"/>
        <polygon points="198,165 235,220 196,210" fill="#EF4444" stroke="{INK}" stroke-width="8"/>
        <polygon points="122,210 178,210 150,270" fill="#F97316"/>
        """
    elif prop_id == "coin_stack":
        body = f"""
        <ellipse cx="150" cy="220" rx="80" ry="26" fill="#D97706" stroke="{INK}" stroke-width="8"/>
        <ellipse cx="150" cy="182" rx="80" ry="26" fill="#F59E0B" stroke="{INK}" stroke-width="8"/>
        <ellipse cx="150" cy="144" rx="80" ry="26" fill="#FACC15" stroke="{INK}" stroke-width="8"/>
        <ellipse cx="150" cy="106" rx="80" ry="26" fill="#FEF08A" stroke="{INK}" stroke-width="8"/>
        """
    elif prop_id == "chart_up":
        body = f"""
        <rect x="45" y="45" width="210" height="210" rx="24" fill="#FFFFFF" stroke="{INK}" stroke-width="10"/>
        <polyline points="75,205 130,155 170,175 225,90" fill="none" stroke="#10B981" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/>
        <polygon points="225,90 192,98 220,126" fill="#10B981"/>
        """
    elif prop_id == "chart_down":
        body = f"""
        <rect x="45" y="45" width="210" height="210" rx="24" fill="#FFFFFF" stroke="{INK}" stroke-width="10"/>
        <polyline points="75,95 130,145 170,125 225,210" fill="none" stroke="#EF4444" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/>
        <polygon points="225,210 222,174 192,198" fill="#EF4444"/>
        """
    elif prop_id == "document":
        body = f"""
        <rect x="65" y="40" width="170" height="220" rx="18" fill="#FFFFFF" stroke="{INK}" stroke-width="10"/>
        <line x1="100" y1="100" x2="200" y2="100" stroke="#2563EB" stroke-width="12" stroke-linecap="round"/>
        <line x1="100" y1="145" x2="200" y2="145" stroke="#94A3B8" stroke-width="10" stroke-linecap="round"/>
        <line x1="100" y1="185" x2="170" y2="185" stroke="#94A3B8" stroke-width="10" stroke-linecap="round"/>
        """
    elif prop_id == "laptop":
        body = f"""
        <rect x="55" y="65" width="190" height="130" rx="14" fill="#334155" stroke="{INK}" stroke-width="10"/>
        <rect x="73" y="83" width="154" height="94" rx="6" fill="#38BDF8"/>
        <polygon points="35,195 265,195 282,228 18,228" fill="#CBD5E1" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>
        """
    elif prop_id == "globe":
        body = f"""
        <circle cx="150" cy="150" r="95" fill="#38BDF8" stroke="{INK}" stroke-width="10"/>
        <ellipse cx="150" cy="150" rx="45" ry="95" fill="none" stroke="{INK}" stroke-width="8"/>
        <line x1="55" y1="150" x2="245" y2="150" stroke="{INK}" stroke-width="8"/>
        <circle cx="122" cy="118" r="24" fill="#10B981" opacity="0.85"/>
        <circle cx="184" cy="175" r="30" fill="#10B981" opacity="0.85"/>
        """
    elif prop_id == "clock":
        body = f"""
        <circle cx="150" cy="150" r="92" fill="#FFFFFF" stroke="{INK}" stroke-width="12"/>
        <line x1="150" y1="150" x2="150" y2="92" stroke="{INK}" stroke-width="12" stroke-linecap="round"/>
        <line x1="150" y1="150" x2="202" y2="165" stroke="#DC2626" stroke-width="10" stroke-linecap="round"/>
        <circle cx="150" cy="150" r="10" fill="{INK}"/>
        """
    elif prop_id == "megaphone":
        body = f"""
        <polygon points="60,130 220,65 220,215 60,170" fill="#F97316" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>
        <rect x="95" y="170" width="32" height="68" rx="8" fill="#334155" stroke="{INK}" stroke-width="8"/>
        """
    elif prop_id == "trophy":
        body = f"""
        <path d="M90,60 L210,60 L195,155 Q150,190 105,155 Z" fill="#FACC15" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>
        <rect x="135" y="165" width="30" height="45" fill="#D97706" stroke="{INK}" stroke-width="8"/>
        <rect x="95" y="210" width="110" height="32" rx="8" fill="#92400E" stroke="{INK}" stroke-width="8"/>
        """
    elif prop_id == "gear":
        body = f"""
        <circle cx="150" cy="150" r="78" fill="#64748B" stroke="{INK}" stroke-width="14" stroke-dasharray="28 18"/>
        <circle cx="150" cy="150" r="56" fill="#94A3B8" stroke="{INK}" stroke-width="8"/>
        <circle cx="150" cy="150" r="24" fill="#F8FAFC" stroke="{INK}" stroke-width="8"/>
        """
    # 12 New props
    elif prop_id == "smartphone":
        body = f"""
        <rect x="82" y="34" width="136" height="232" rx="26" fill="#1E293B" stroke="{INK}" stroke-width="10"/>
        <rect x="98" y="64" width="104" height="162" rx="10" fill="#38BDF8"/>
        <circle cx="150" cy="246" r="10" fill="#CBD5E1"/>
        """
    elif prop_id == "microchip":
        body = f"""
        <rect x="76" y="76" width="148" height="148" rx="18" fill="#334155" stroke="{INK}" stroke-width="10"/>
        <rect x="108" y="108" width="84" height="84" rx="10" fill="#10B981" stroke="{INK}" stroke-width="7"/>
        <line x1="110" y1="42" x2="110" y2="76" stroke="#FACC15" stroke-width="10" stroke-linecap="round"/>
        <line x1="150" y1="42" x2="150" y2="76" stroke="#FACC15" stroke-width="10" stroke-linecap="round"/>
        <line x1="190" y1="42" x2="190" y2="76" stroke="#FACC15" stroke-width="10" stroke-linecap="round"/>
        <line x1="110" y1="224" x2="110" y2="258" stroke="#FACC15" stroke-width="10" stroke-linecap="round"/>
        <line x1="150" y1="224" x2="150" y2="258" stroke="#FACC15" stroke-width="10" stroke-linecap="round"/>
        <line x1="190" y1="224" x2="190" y2="258" stroke="#FACC15" stroke-width="10" stroke-linecap="round"/>
        """
    elif prop_id == "satellite":
        body = f"""
        <rect x="34" y="112" width="76" height="76" rx="8" fill="#2563EB" stroke="{INK}" stroke-width="8"/>
        <rect x="190" y="112" width="76" height="76" rx="8" fill="#2563EB" stroke="{INK}" stroke-width="8"/>
        <rect x="116" y="96" width="68" height="108" rx="14" fill="#F8FAFC" stroke="{INK}" stroke-width="10"/>
        <circle cx="150" cy="150" r="16" fill="#F59E0B" stroke="{INK}" stroke-width="6"/>
        """
    elif prop_id == "atom":
        body = f"""
        <ellipse cx="150" cy="150" rx="108" ry="42" fill="none" stroke="#38BDF8" stroke-width="10" transform="rotate(30 150 150)"/>
        <ellipse cx="150" cy="150" rx="108" ry="42" fill="none" stroke="#A855F7" stroke-width="10" transform="rotate(-30 150 150)"/>
        <ellipse cx="150" cy="150" rx="108" ry="42" fill="none" stroke="#10B981" stroke-width="10" transform="rotate(90 150 150)"/>
        <circle cx="150" cy="150" r="22" fill="#FACC15" stroke="{INK}" stroke-width="7"/>
        """
    elif prop_id == "dna_helix":
        body = f"""
        <path d="M92,46 Q208,98 92,150 Q208,202 92,254" fill="none" stroke="#EC4899" stroke-width="14" stroke-linecap="round"/>
        <path d="M208,46 Q92,98 208,150 Q92,202 208,254" fill="none" stroke="#06B6D4" stroke-width="14" stroke-linecap="round"/>
        <line x1="112" y1="88" x2="188" y2="88" stroke="{INK}" stroke-width="8"/>
        <line x1="112" y1="150" x2="188" y2="150" stroke="{INK}" stroke-width="8"/>
        <line x1="112" y1="212" x2="188" y2="212" stroke="{INK}" stroke-width="8"/>
        """
    elif prop_id == "banknote":
        body = f"""
        <rect x="36" y="84" width="228" height="132" rx="18" fill="#10B981" stroke="{INK}" stroke-width="10"/>
        <rect x="56" y="102" width="188" height="96" rx="12" fill="#A7F3D0" stroke="{INK}" stroke-width="6"/>
        <circle cx="150" cy="150" r="32" fill="#10B981" stroke="{INK}" stroke-width="6"/>
        """
    elif prop_id == "shield":
        body = f"""
        <path d="M150,36 L246,74 L232,184 Q198,242 150,264 Q102,242 68,184 L54,74 Z" fill="#2563EB" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>
        <polyline points="116,148 142,174 192,118" fill="none" stroke="#FFFFFF" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>
        """
    elif prop_id == "scale_justice":
        body = f"""
        <line x1="150" y1="54" x2="150" y2="238" stroke="#F59E0B" stroke-width="14" stroke-linecap="round"/>
        <line x1="68" y1="92" x2="232" y2="92" stroke="#F59E0B" stroke-width="12" stroke-linecap="round"/>
        <polygon points="68,92 40,174 96,174" fill="#FDE047" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <polygon points="232,92 204,174 260,174" fill="#FDE047" stroke="{INK}" stroke-width="8" stroke-linejoin="round"/>
        <rect x="98" y="232" width="104" height="24" rx="8" fill="#78350F" stroke="{INK}" stroke-width="7"/>
        """
    elif prop_id == "solar_panel":
        body = f"""
        <polygon points="40,210 92,82 260,82 212,210" fill="#1D4ED8" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>
        <line x1="66" y1="146" x2="236" y2="146" stroke="#93C5FD" stroke-width="7"/>
        <line x1="150" y1="82" x2="126" y2="210" stroke="#93C5FD" stroke-width="7"/>
        <rect x="132" y="210" width="36" height="44" rx="6" fill="#64748B" stroke="{INK}" stroke-width="7"/>
        """
    elif prop_id == "stethoscope_prop":
        body = f"""
        <path d="M84,62 L84,132 Q84,198 148,198 Q212,198 212,132 L212,62" fill="none" stroke="#334155" stroke-width="14" stroke-linecap="round"/>
        <circle cx="148" cy="236" r="28" fill="#06B6D4" stroke="{INK}" stroke-width="9"/>
        <line x1="148" y1="198" x2="148" y2="208" stroke="#334155" stroke-width="14"/>
        """
    elif prop_id == "book_open":
        body = f"""
        <path d="M150,78 Q104,54 46,74 L46,222 Q104,202 150,226 Q196,202 254,222 L254,74 Q196,54 150,78 Z" fill="#FEF3C7" stroke="{INK}" stroke-width="10" stroke-linejoin="round"/>
        <line x1="150" y1="78" x2="150" y2="226" stroke="{INK}" stroke-width="8"/>
        <line x1="72" y1="118" x2="126" y2="114" stroke="#94A3B8" stroke-width="7"/>
        <line x1="174" y1="114" x2="228" y2="118" stroke="#94A3B8" stroke-width="7"/>
        """
    elif prop_id == "compass":
        body = f"""
        <circle cx="150" cy="150" r="96" fill="#FFFFFF" stroke="{INK}" stroke-width="12"/>
        <polygon points="150,74 176,150 150,150 124,150" fill="#EF4444" stroke="{INK}" stroke-width="6"/>
        <polygon points="150,226 176,150 150,150 124,150" fill="#334155" stroke="{INK}" stroke-width="6"/>
        <circle cx="150" cy="150" r="14" fill="#FACC15" stroke="{INK}" stroke-width="6"/>
        """
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300">{body}</svg>'


def _is_manifest_up_to_date(manifest_path: Path) -> bool:
    if not manifest_path.exists():
        return False
    existing = read_json(manifest_path, default={}) or {}
    return (
        len(existing.get("characters", [])) == len(CHARACTERS)
        and len(existing.get("expressions", [])) == len(EXPRESSIONS)
        and len(existing.get("backgrounds", [])) == len(BACKGROUNDS)
        and len(existing.get("props", [])) == len(PROPS)
        and existing.get("actions") == CHARACTER_ACTIONS
    )


def ensure_asset_kit(assets_dir: str | Path = "assets", force: bool = False) -> dict[str, Any]:
    """Generate layered character, expression, background, and prop assets + manifest.json."""
    root = resolve_path(assets_dir)
    manifest_path = root / "manifest.json"
    if not force and _is_manifest_up_to_date(manifest_path):
        return {
            "characters": [{"id": c.id, "role": c.role} for c in CHARACTERS],
            "expressions": EXPRESSIONS,
            "backgrounds": [{"id": b["id"], "label": b["label"]} for b in BACKGROUNDS],
            "props": PROPS,
            "actions": CHARACTER_ACTIONS,
            "assets_dir": str(root),
        }

    # 1. Layered Characters (body + head)
    char_manifest = []
    for c in CHARACTERS:
        cdir = root / "characters" / c.id
        _render_svg_to_png(_body_svg(c), cdir / "body.svg", cdir / "body.png", 500, 500)
        _render_svg_to_png(_head_svg(c), cdir / "head.svg", cdir / "head.png", 400, 400)
        char_manifest.append({"id": c.id, "role": c.role})

    # 2. Layered Expressions
    for expr in EXPRESSIONS:
        edir = root / "expressions"
        _render_svg_to_png(_expression_svg(expr), edir / f"{expr}.svg", edir / f"{expr}.png", 400, 400)

    # 3. 36 Original 9:16 Backgrounds
    bg_manifest = []
    for bg in BACKGROUNDS:
        bdir = root / "backgrounds"
        _render_svg_to_png(_background_svg(bg), bdir / f"{bg['id']}.svg", bdir / f"{bg['id']}.png", 1080, 1920)
        bg_manifest.append({"id": bg["id"], "label": bg["label"]})

    # 4. 24 Original Props
    for prop in PROPS:
        pdir = root / "props"
        _render_svg_to_png(_prop_svg(prop), pdir / f"{prop}.svg", pdir / f"{prop}.png", 300, 300)

    manifest = {
        "characters": char_manifest,
        "expressions": EXPRESSIONS,
        "backgrounds": bg_manifest,
        "props": PROPS,
        "actions": CHARACTER_ACTIONS,
    }
    write_json(manifest_path, manifest)
    return manifest


if __name__ == "__main__":
    info = ensure_asset_kit(force=True)
    print(
        f"Generated asset kit: {len(info['characters'])} characters, "
        f"{len(info['expressions'])} expressions, "
        f"{len(info['backgrounds'])} backgrounds, "
        f"{len(info['props'])} props, "
        f"{len(info['actions'])} character actions."
    )
