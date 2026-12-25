"""Refined Obsidian Dark & Crisp Light design tokens for WallMotion Desktop."""

from __future__ import annotations

# Tuples follow CustomTkinter (light_color, dark_color) convention
COLORS = {
    "bg_root": ("#F1F5F9", "#080C14"),
    "bg_sidebar": ("#E8EEF6", "#0C1220"),
    "bg_card": ("#FFFFFF", "#111827"),
    "bg_card_elevated": ("#F8FAFC", "#151E32"),
    "bg_card_hover": ("#F1F5F9", "#1A253D"),
    "bg_inset": ("#F1F5F9", "#090E1A"),
    "border": ("#CBD5E1", "#1E2A42"),
    "border_strong": ("#94A3B8", "#2B3B5C"),
    "border_active": ("#3B82F6", "#38BDF8"),
    "accent": ("#4F46E5", "#4F46E5"),
    "accent_hover": ("#4338CA", "#6366F1"),
    "accent_soft": ("#E0E7FF", "#1A2444"),
    "accent_text": ("#4338CA", "#38BDF8"),
    "btn_secondary": ("#E2E8F0", "#182238"),
    "btn_secondary_hover": ("#CBD5E1", "#22304E"),
    "success": ("#059669", "#10B981"),
    "success_soft": ("#D1FAE5", "#0B2922"),
    "warning": ("#D97706", "#F59E0B"),
    "warning_soft": ("#FEF3C7", "#2B210B"),
    "danger": ("#E11D48", "#F43F5E"),
    "danger_soft": ("#FFE4E6", "#2A121C"),
    "danger_hover": ("#BE123C", "#E11D48"),
    "text_primary": ("#0F172A", "#F8FAFC"),
    "text_secondary": ("#475569", "#94A3B8"),
    "text_muted": ("#64748B", "#64748B"),
}

FONTS = {
    "brand": ("Segoe UI", 19, "bold"),
    "h1": ("Segoe UI", 22, "bold"),
    "h2": ("Segoe UI", 15, "bold"),
    "h3": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 13),
    "body_bold": ("Segoe UI", 13, "bold"),
    "small": ("Segoe UI", 12),
    "small_bold": ("Segoe UI", 12, "bold"),
    "caption": ("Segoe UI", 11),
    "kpi": ("Consolas", 15, "bold"),
    "mono": ("Consolas", 12),
    "mono_small": ("Consolas", 11),
}

RADIUS = {
    "card": 14,
    "button": 10,
    "pill": 8,
}
