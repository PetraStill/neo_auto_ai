from __future__ import annotations

import sys
from pathlib import Path

# Додаємо батьківську директорію в sys.path, щоб імпорти
# `task_001_travel_planner.*` працювали як із repo root, так і з папки проєкту.
PROJECT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = PROJECT_DIR.parent

workspace_str = str(WORKSPACE_DIR)
if workspace_str not in sys.path:
    sys.path.insert(0, workspace_str)

