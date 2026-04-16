"""App-provided reindex command for the full project example."""

from apps.content.models import Article
from framework.management import BaseCommand


class Command(BaseCommand):
    """Mark all articles as indexed."""

    name = "reindex"
    help = "Mark all articles as indexed."
    requires_db = True

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        """Register command flags."""
        parser.add_argument("--dry-run", action="store_true")

    async def handle(self, *, dry_run: bool = False) -> None:
        """Reindex all articles."""
        count = await Article.all().count()
        self.write(f"Found {count} articles.")
        if dry_run:
            self.warning("Dry run - no changes made.")
            return
        updated = await Article.all().update(indexed=True)
        self.success(f"Reindexed {updated} articles.")
