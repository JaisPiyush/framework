"""Blog project management script."""

import os
import sys

# Add blog_project to sys.path so 'project' and 'apps' are importable.
sys.path.insert(0, os.path.dirname(__file__))

from framework.manager import manager  # noqa: E402

if __name__ == "__main__":
    os.environ.setdefault("FRAMEWORK_SETTINGS_MODULE", "project.settings")
    manager.run()
