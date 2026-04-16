"""CLI entry point for the full-project example."""

import os

from framework.manager import manager


if __name__ == "__main__":
    os.environ.setdefault("FRAMEWORK_SETTINGS_MODULE", "project.settings")
    manager.run()
