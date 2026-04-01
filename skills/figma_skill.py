"""
Figma Skill — read design files, extract tokens, get component specs.

Official MCP: figma-developer-mcp (GLips/figma-context-mcp) — in .mcp.json
Official REST API: https://www.figma.com/developers/api
Official Docs: https://developers.figma.com

Use the MCP server for interactive work (Claude reads frames, extracts specs).
Use this skill for programmatic/batch operations (extract all tokens, generate code).

Authentication: Figma Personal Access Token (Settings → Account → Personal access tokens)
"""
import os
import httpx
from typing import Any
from dotenv import load_dotenv

load_dotenv()

FIGMA_API = "https://api.figma.com/v1"


def _figma_headers() -> dict:
    return {
        "X-Figma-Token": os.environ["FIGMA_API_KEY"],
        "Content-Type": "application/json",
    }


def _get(path: str, params: dict = None) -> dict:
    with httpx.Client(timeout=60) as client:
        r = client.get(f"{FIGMA_API}{path}", headers=_figma_headers(), params=params or {})
        r.raise_for_status()
        data = r.json()
        if data.get("err"):
            raise ValueError(f"Figma API error: {data['err']}")
        return data


def _post(path: str, payload: dict) -> dict:
    with httpx.Client(timeout=60) as client:
        r = client.post(f"{FIGMA_API}{path}", headers=_figma_headers(), json=payload)
        r.raise_for_status()
        return r.json()


# ── File operations ───────────────────────────────────────────────────────────

def get_file(file_key: str, depth: int = None) -> dict:
    """
    Get a Figma file. file_key is from the URL:
    figma.com/file/<file_key>/...

    depth: how deep to traverse the node tree (None = full file, use 2-3 for large files)
    """
    params = {}
    if depth:
        params["depth"] = depth
    return _get(f"/files/{file_key}", params)


def get_file_nodes(file_key: str, node_ids: list[str]) -> dict:
    """Get specific nodes from a file by ID."""
    return _get(f"/files/{file_key}/nodes", {"ids": ",".join(node_ids)})


def get_file_components(file_key: str) -> dict:
    """Get all components defined in a file."""
    return _get(f"/files/{file_key}/components")


def get_file_component_sets(file_key: str) -> dict:
    """Get all component sets (variants) in a file."""
    return _get(f"/files/{file_key}/component_sets")


def get_file_styles(file_key: str) -> dict:
    """Get all styles (colors, text, effects, grids) in a file."""
    return _get(f"/files/{file_key}/styles")


# ── Images ────────────────────────────────────────────────────────────────────

def export_nodes_as_images(file_key: str, node_ids: list[str],
                            format: str = "png", scale: float = 2.0) -> dict:
    """
    Export nodes as images.
    format: 'png' | 'svg' | 'pdf' | 'jpg'
    scale: 0.5 to 4.0 (2.0 = @2x retina)
    Returns dict of {node_id: image_url}
    """
    params = {
        "ids": ",".join(node_ids),
        "format": format,
        "scale": scale,
    }
    data = _get(f"/images/{file_key}", params)
    return data.get("images", {})


def export_svg(file_key: str, node_ids: list[str]) -> dict:
    """Export nodes as SVG — best for icons and vector graphics."""
    return export_nodes_as_images(file_key, node_ids, format="svg")


# ── Design Tokens ─────────────────────────────────────────────────────────────

def extract_color_tokens(file_key: str) -> list[dict]:
    """
    Extract all color styles from a file as design tokens.
    Returns list of {name, hex, rgba, style_id} ready for use in code.
    """
    styles_data = get_file_styles(file_key)
    styles = styles_data.get("meta", {}).get("styles", [])
    color_styles = [s for s in styles if s.get("style_type") == "FILL"]

    tokens = []
    for style in color_styles:
        node_data = get_file_nodes(file_key, [style["node_id"]])
        node = node_data.get("nodes", {}).get(style["node_id"], {}).get("document", {})
        fills = node.get("fills", [])
        if fills and fills[0].get("type") == "SOLID":
            color = fills[0]["color"]
            r, g, b = int(color["r"] * 255), int(color["g"] * 255), int(color["b"] * 255)
            a = color.get("a", 1.0)
            tokens.append({
                "name": style["name"],
                "style_id": style["key"],
                "hex": f"#{r:02x}{g:02x}{b:02x}",
                "rgba": f"rgba({r},{g},{b},{a:.2f})",
            })
    return tokens


def extract_text_styles(file_key: str) -> list[dict]:
    """
    Extract all text styles as design tokens.
    Returns list with font family, size, weight, line height, etc.
    """
    styles_data = get_file_styles(file_key)
    styles = styles_data.get("meta", {}).get("styles", [])
    text_styles = [s for s in styles if s.get("style_type") == "TEXT"]

    tokens = []
    for style in text_styles:
        node_data = get_file_nodes(file_key, [style["node_id"]])
        node = node_data.get("nodes", {}).get(style["node_id"], {}).get("document", {})
        style_obj = node.get("style", {})
        tokens.append({
            "name": style["name"],
            "style_id": style["key"],
            "font_family": style_obj.get("fontFamily"),
            "font_size": style_obj.get("fontSize"),
            "font_weight": style_obj.get("fontWeight"),
            "line_height": style_obj.get("lineHeightPx"),
            "letter_spacing": style_obj.get("letterSpacing"),
            "text_transform": style_obj.get("textCase"),
        })
    return tokens


def generate_css_variables(file_key: str) -> str:
    """
    Generate CSS custom properties from Figma design tokens.
    Ready to paste into your :root {} block.
    """
    colors = extract_color_tokens(file_key)
    texts = extract_text_styles(file_key)

    lines = [":root {", "  /* Colors */"]
    for c in colors:
        var_name = c["name"].lower().replace("/", "-").replace(" ", "-")
        lines.append(f"  --color-{var_name}: {c['hex']};")

    lines.append("  /* Typography */")
    for t in texts:
        var_name = t["name"].lower().replace("/", "-").replace(" ", "-")
        if t.get("font_size"):
            lines.append(f"  --text-{var_name}-size: {t['font_size']}px;")
        if t.get("font_weight"):
            lines.append(f"  --text-{var_name}-weight: {t['font_weight']};")
        if t.get("line_height"):
            lines.append(f"  --text-{var_name}-line-height: {t['line_height']}px;")
    lines.append("}")
    return "\n".join(lines)


def generate_tailwind_config(file_key: str) -> dict:
    """
    Generate a Tailwind config colors object from Figma color tokens.
    Returns a dict to merge into your tailwind.config.js theme.extend.colors
    """
    colors = extract_color_tokens(file_key)
    config = {}
    for c in colors:
        # Convert "Brand/Primary/500" → {"Brand": {"Primary": {"500": "#hex"}}}
        parts = c["name"].split("/")
        current = config
        for part in parts[:-1]:
            key = part.strip().lower().replace(" ", "-")
            current = current.setdefault(key, {})
        last_key = parts[-1].strip().lower().replace(" ", "-")
        current[last_key] = c["hex"]
    return config


# ── Comments ──────────────────────────────────────────────────────────────────

def get_comments(file_key: str) -> list[dict]:
    """Get all comments on a file."""
    data = _get(f"/files/{file_key}/comments")
    return data.get("comments", [])


def post_comment(file_key: str, message: str, node_id: str = None,
                  x: float = None, y: float = None) -> dict:
    """Post a comment on a file, optionally anchored to a node or position."""
    payload = {"message": message}
    if node_id:
        payload["client_meta"] = {"node_id": node_id}
    elif x is not None and y is not None:
        payload["client_meta"] = {"x": x, "y": y}
    return _post(f"/files/{file_key}/comments", payload)


# ── Team / Project ────────────────────────────────────────────────────────────

def get_team_projects(team_id: str) -> list[dict]:
    """List all projects in a Figma team."""
    data = _get(f"/teams/{team_id}/projects")
    return data.get("projects", [])


def get_project_files(project_id: str) -> list[dict]:
    """List all files in a project."""
    data = _get(f"/projects/{project_id}/files")
    return data.get("files", [])


def get_team_components(team_id: str) -> list[dict]:
    """Get all published components in a team library."""
    data = _get(f"/teams/{team_id}/components")
    return data.get("meta", {}).get("components", [])


# ── Variables (Figma Variables API — design tokens v2) ───────────────────────

def get_local_variables(file_key: str) -> dict:
    """
    Get all variables and variable collections (Figma's native design token system).
    Requires a Figma Organization plan.
    """
    return _get(f"/files/{file_key}/variables/local")


def export_variables_as_json(file_key: str) -> dict:
    """
    Export Figma variables in W3C Design Tokens format.
    Compatible with Style Dictionary, Theo, and other token processors.
    """
    data = get_local_variables(file_key)
    variables = data.get("meta", {}).get("variables", {})
    collections = data.get("meta", {}).get("variableCollections", {})

    output = {}
    for var_id, var in variables.items():
        collection = collections.get(var.get("variableCollectionId"), {})
        collection_name = collection.get("name", "default")
        var_name = var.get("name", "")
        value_by_mode = var.get("valuesByMode", {})

        first_mode_id = next(iter(value_by_mode), None)
        value = value_by_mode.get(first_mode_id)

        output.setdefault(collection_name, {})[var_name] = {
            "$value": value,
            "$type": var.get("resolvedType", "").lower(),
        }
    return output
