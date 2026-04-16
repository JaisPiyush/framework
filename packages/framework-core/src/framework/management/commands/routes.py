"""Built-in ``routes`` command."""

from __future__ import annotations

import argparse
import json
from typing import Any

from framework.management import BaseCommand
from framework.resolution import build_plan


def _endpoint_label(endpoint: Any) -> str:
    """Return a stable module-qualified endpoint label."""
    return f"{endpoint.__module__}:{endpoint.__qualname__}"


class Command(BaseCommand):
    """Print the resolved route table."""

    name = "routes"
    help = "Print the resolved URL table."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Add routes CLI flags."""
        parser.add_argument("--format", choices=["table", "json"], default="table")

    async def handle(self, **options: object) -> None:
        """Render the project route table."""
        output_format = str(options.get("format", "table"))
        router = self._manager._load_root_router()
        records = router.build()
        rows: list[dict[str, Any]] = []
        for record in records:
            plan = build_plan(record.endpoint, record.path)
            rows.append(
                {
                    "method": ", ".join(record.methods),
                    "path": record.path,
                    "name": record.name or "",
                    "handler": _endpoint_label(record.endpoint),
                    "transports": sorted(plan.transports),
                }
            )
        if output_format == "json":
            self.write(json.dumps(rows, indent=2))
            return
        self.write("METHOD PATH NAME HANDLER TRANSPORTS")
        for row in rows:
            transports = ",".join(row["transports"])
            self.write(f"{row['method']} {row['path']} {row['name']} {row['handler']} {transports}")
