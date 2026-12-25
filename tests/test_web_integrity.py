"""Integrity tests for the WallMotion static Download Landing Page (web/)."""

from __future__ import annotations

import re
from pathlib import Path


WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def test_web_required_files_exist() -> None:
    for fname in ("index.html", "styles.css", "app.js", "favicon.svg", "README.md"):
        assert (WEB_DIR / fname).exists(), f"Missing web/{fname}"


def test_web_config_constants_and_dom_wiring() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    js = (WEB_DIR / "app.js").read_text(encoding="utf-8")

    # Verify top-level release config variables exist near top of app.js
    head_js = js[:650]
    for const_name in ("DOWNLOAD_URL", "APP_VERSION", "FILE_SIZE", "SHA256_HASH"):
        assert f"const {const_name}" in head_js

    # Verify every getElementById(...) in app.js exists in index.html
    referenced_ids = set(re.findall(r'getElementById\(["\']([^"\']+)["\']\)', js))
    assert len(referenced_ids) >= 30
    for dom_id in referenced_ids:
        assert f'id="{dom_id}"' in html, f"Missing id='{dom_id}' in index.html"

    # Verify required landing page sections exist
    for section_id in ("features", "requirements", "install", "changelog", "faq", "sha256-box"):
        assert f'id="{section_id}"' in html
