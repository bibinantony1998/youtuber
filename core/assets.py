"""Procedural SVG/PNG original asset kit generator for 9:16 flat 2D cartoon explainers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cairosvg

from core.config import resolve_path, write_json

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
    CharacterSpec("maya", "Founder & Strategist", "#D99B72", "#C48258", "#2B2118", "bob", "blazer", "#0D9488", "#F8FAFC", "glasses"),
    CharacterSpec("arjun", "Engineer & Builder", "#C68652", "#A96E3E", "#1E1B18", "curly", "hoodie", "#2563EB", "#93C5FD", "none"),
    CharacterSpec("elena", "Historian & Storyteller", "#F4C2A1", "#DFAA88", "#5C3A21", "bun", "cardigan", "#D97706", "#FEF3C7", "none"),
    CharacterSpec("vikram", "Executive & Investor", "#B87A52", "#9D613B", "#1F2937", "parted", "suit", "#334155", "#DC2626", "mustache"),
    CharacterSpec("kenji", "Scientist & Researcher", "#F2C6A7", "#DBAD8C", "#18181B", "spiky", "labcoat", "#F8FAFC", "#10B981", "goggles"),
    CharacterSpec("zara", "Economist & Analyst", "#7A4B31", "#613821", "#141414", "braided_crown", "turtleneck", "#7C3AED", "#DDD6FE", "earrings"),
    CharacterSpec("leo", "Artisan & Inventor", "#E0AC82", "#C79065", "#4A2E1B", "wavy", "apron", "#EA580C", "#FEFCE8", "none"),
    CharacterSpec("nora", "Journalist & Explorer", "#A96F47", "#8E5834", "#291D16", "short_side", "trench", "#15803D", "#DCFCE7", "beret"),
]

EXPRESSIONS = ["neutral", "happy", "thinking", "surprised", "determined", "worried"]

BACKGROUNDS: list[dict[str, Any]] = [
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
]

PROPS = [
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
    # 500x500 canvas; shoulders/torso cleanly proportioned for round-headed flat cartoon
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
  <!-- Waist Base -->
  <rect x="172" y="395" width="66" height="92" rx="22" fill="#1E293B" stroke="{INK}" stroke-width="{STROKE_W}"/>
  <rect x="262" y="395" width="66" height="92" rx="22" fill="#1E293B" stroke="{INK}" stroke-width="{STROKE_W}"/>
</svg>"""


def _head_svg(c: CharacterSpec) -> str:
    # 400x400 canvas centered around (200, 210), radius 118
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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">
  {brows}
  {eyes}
  {mouth}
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
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300">{body}</svg>'


def ensure_asset_kit(assets_dir: str | Path = "assets", force: bool = False) -> dict[str, Any]:
    """Generate layered character, expression, background, and prop assets + manifest.json."""
    root = resolve_path(assets_dir)
    manifest_path = root / "manifest.json"
    if manifest_path.exists() and not force:
        return {
            "characters": [c.id for c in CHARACTERS],
            "expressions": EXPRESSIONS,
            "backgrounds": [b["id"] for b in BACKGROUNDS],
            "props": PROPS,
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

    # 3. 18 Original 9:16 Backgrounds
    bg_manifest = []
    for bg in BACKGROUNDS:
        bdir = root / "backgrounds"
        _render_svg_to_png(_background_svg(bg), bdir / f"{bg['id']}.svg", bdir / f"{bg['id']}.png", 1080, 1920)
        bg_manifest.append({"id": bg["id"], "label": bg["label"]})

    # 4. 12 Original Props
    for prop in PROPS:
        pdir = root / "props"
        _render_svg_to_png(_prop_svg(prop), pdir / f"{prop}.svg", pdir / f"{prop}.png", 300, 300)

    manifest = {
        "characters": char_manifest,
        "expressions": EXPRESSIONS,
        "backgrounds": bg_manifest,
        "props": PROPS,
    }
    write_json(manifest_path, manifest)
    return manifest


if __name__ == "__main__":
    info = ensure_asset_kit(force=True)
    print(
        f"Generated asset kit: {len(info['characters'])} characters, "
        f"{len(info['expressions'])} expressions, "
        f"{len(info['backgrounds'])} backgrounds, "
        f"{len(info['props'])} props."
    )
