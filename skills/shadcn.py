"""
Shadcn/ui Skill — install, list, and manage Shadcn components.

Always fetches latest component definitions. Never uses cached/outdated versions.
Requires: Node.js + a Next.js project initialized with `npx shadcn@latest init`
"""
import subprocess
import json
import os
from pathlib import Path


# ── Complete Shadcn component registry ───────────────────────────────────────
# Grouped by category for easy discovery
SHADCN_COMPONENTS = {
    "layout": [
        "card", "separator", "scroll-area", "resizable", "sidebar",
    ],
    "navigation": [
        "breadcrumb", "menubar", "navigation-menu", "pagination",
        "tabs", "command",
    ],
    "forms": [
        "button", "input", "textarea", "select", "checkbox", "radio-group",
        "switch", "slider", "label", "form", "input-otp", "toggle",
        "toggle-group",
    ],
    "data_display": [
        "table", "badge", "avatar", "calendar", "chart",
        "progress", "skeleton",
    ],
    "feedback": [
        "alert", "alert-dialog", "toast", "sonner", "tooltip",
        "hover-card",
    ],
    "overlay": [
        "dialog", "drawer", "popover", "sheet", "context-menu",
        "dropdown-menu",
    ],
    "typography": [
        "accordion", "collapsible",
    ],
}

ALL_COMPONENTS = [c for group in SHADCN_COMPONENTS.values() for c in group]


def install(components: list[str] | str, project_dir: str = ".") -> dict:
    """
    Install one or more Shadcn components.
    Always uses `npx shadcn@latest` — gets the current version every time.

    Usage:
        install(["button", "card", "form"])
        install("dialog")
    """
    if isinstance(components, str):
        components = [components]

    # Validate component names
    invalid = [c for c in components if c not in ALL_COMPONENTS]
    if invalid:
        available_similar = [
            a for a in ALL_COMPONENTS
            if any(word in a for word in " ".join(invalid).split("-"))
        ]
        return {
            "success": False,
            "error": f"Unknown components: {invalid}",
            "did_you_mean": available_similar[:5],
        }

    cmd = ["npx", "shadcn@latest", "add", "--yes"] + components
    result = subprocess.run(cmd, cwd=project_dir, capture_output=True, text=True)

    if result.returncode != 0:
        return {
            "success": False,
            "components": components,
            "error": result.stderr,
            "stdout": result.stdout,
        }

    return {
        "success": True,
        "components": components,
        "output": result.stdout,
        "paths": [f"components/ui/{c}.tsx" for c in components],
    }


def init(project_dir: str = ".", style: str = "default", base_color: str = "slate") -> dict:
    """
    Initialize Shadcn in a new project.
    Run this once when setting up a new Next.js project.

    style: 'default' | 'new-york'
    base_color: 'slate' | 'gray' | 'zinc' | 'neutral' | 'stone'
    """
    cmd = [
        "npx", "shadcn@latest", "init",
        "--yes",
        f"--style={style}",
        f"--base-color={base_color}",
        "--css-variables",
    ]
    result = subprocess.run(cmd, cwd=project_dir, capture_output=True, text=True)
    return {
        "success": result.returncode == 0,
        "output": result.stdout,
        "error": result.stderr if result.returncode != 0 else None,
    }


def list_installed(project_dir: str = ".") -> list[str]:
    """List all Shadcn components currently installed in the project."""
    ui_dir = Path(project_dir) / "components" / "ui"
    if not ui_dir.exists():
        return []
    return [f.stem for f in ui_dir.glob("*.tsx")]


def get_component_for_task(task_description: str) -> list[str]:
    """
    Given a task description, recommend which Shadcn components to use.
    Returns a list of component names to install.

    Usage:
        components = get_component_for_task("build a user profile settings page")
        install(components)
    """
    task = task_description.lower()
    recommendations = set()

    # Pattern matching for common UI patterns
    patterns = {
        ("form", "input", "submit", "register", "login", "sign"): ["form", "input", "label", "button"],
        ("table", "list", "data", "grid"): ["table", "badge", "pagination"],
        ("modal", "dialog", "popup", "confirm"): ["dialog", "button"],
        ("dropdown", "menu", "select", "options"): ["dropdown-menu", "select"],
        ("card", "profile", "dashboard", "stats"): ["card", "badge", "avatar"],
        ("toast", "notification", "alert", "success", "error"): ["sonner", "alert"],
        ("search", "command", "find"): ["command", "input"],
        ("sidebar", "navigation", "nav"): ["sidebar", "navigation-menu"],
        ("chart", "graph", "analytics"): ["chart", "card"],
        ("upload", "file", "image"): ["button", "progress", "toast"],
        ("calendar", "date", "schedule"): ["calendar", "popover", "button"],
        ("settings", "preference", "toggle"): ["switch", "toggle", "separator", "card"],
        ("tabs", "sections", "panel"): ["tabs", "card"],
        ("accordion", "faq", "collapse"): ["accordion"],
        ("loading", "skeleton", "placeholder"): ["skeleton"],
    }

    for keywords, components in patterns.items():
        if any(kw in task for kw in keywords):
            recommendations.update(components)

    # Always include button (almost everything needs it)
    recommendations.add("button")

    return list(recommendations)


def get_all_categories() -> dict:
    """Return components organized by category."""
    return SHADCN_COMPONENTS


def install_for_task(task_description: str, project_dir: str = ".") -> dict:
    """
    One-shot: recommend AND install components for a given task.

    Usage:
        result = install_for_task("build a data table with search and pagination")
    """
    components = get_component_for_task(task_description)
    print(f"Recommended components for '{task_description}': {components}")
    return install(components, project_dir)
