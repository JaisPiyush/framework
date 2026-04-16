"""Built-in management command registration."""

from framework.management.commands.check import Command as CheckCommand
from framework.management.commands.help import Command as HelpCommand
from framework.management.commands.makemigrations import Command as MakeMigrationsCommand
from framework.management.commands.migrate import Command as MigrateCommand
from framework.management.commands.routes import Command as RoutesCommand
from framework.management.commands.runserver import Command as RunserverCommand
from framework.management.commands.shell import Command as ShellCommand
from framework.management.registry import registry

_BUILTINS = (
    CheckCommand,
    HelpCommand,
    MakeMigrationsCommand,
    MigrateCommand,
    RoutesCommand,
    RunserverCommand,
    ShellCommand,
)


def register_builtin_commands() -> None:
    """Register all built-in commands if they are not already present."""
    for command_class in _BUILTINS:
        if registry.get(command_class.name) is None:
            registry.register(command_class, source="built-in")
