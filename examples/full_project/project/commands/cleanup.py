"""Settings-registered cleanup command for the full project example."""

from framework.management import BaseCommand


class Command(BaseCommand):
    """Delete stale example records."""

    name = "cleanup"
    help = "Delete unindexed articles older than 30 days."
    requires_db = True

    async def handle(self) -> None:
        """Run placeholder cleanup logic."""
        self.success("Cleanup complete.")
