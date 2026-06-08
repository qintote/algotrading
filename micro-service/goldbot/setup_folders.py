"""
Run this script first to create the entire goldbot folder structure.
Usage: python setup_folders.py
"""

import os
from pathlib import Path


FOLDERS = [
    "core",
    "regime",
    "strategy",
    "regime_strategies",
    "trade_management",
    "risk",
    "filters",
    "alerts",
    "logger",
    "dashboard/templates",
    "tests",
    "logs",
    "data",
]


def create_structure() -> None:
    base = Path(__file__).parent

    for folder in FOLDERS:
        path = base / folder
        path.mkdir(parents=True, exist_ok=True)
        print(f"✅ Created directory: {folder}/")

        # Create __init__.py for Python packages (not templates/logs/data)
        if folder not in ("dashboard/templates", "logs", "data"):
            init_file = path / "__init__.py"
            if not init_file.exists():
                init_file.write_text('"""Package init."""\n')
                print(f"   📄 Created {folder}/__init__.py")

    # Create dashboard __init__.py too
    dashboard_init = base / "dashboard" / "__init__.py"
    if not dashboard_init.exists():
        dashboard_init.write_text('"""Package init."""\n')
        print("   📄 Created dashboard/__init__.py")

    # Create empty news_cache.json placeholder
    cache_file = base / "data" / "news_cache.json"
    if not cache_file.exists():
        cache_file.write_text("{}")
        print("   📄 Created data/news_cache.json")

    print("\n✅ All folders created successfully.")
    print("Next steps:")
    print("  pip install -r requirements.txt")
    print("  cp .env.example .env  # then fill in your credentials")
    print("  python main.py")


if __name__ == "__main__":
    create_structure()
