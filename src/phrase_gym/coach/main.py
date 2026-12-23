import argparse
import sys

from phrase_gym.coach.model_folder import move_cached_models
from phrase_gym.coach.routing import CLI_PINS
from phrase_gym.coach.server_api import CoachApi
from phrase_gym.coach.worker import run_coach
from phrase_gym.deploy.coach_service import install_coach_service, uninstall_coach_service
from phrase_gym.deploy.service import ServiceError
from phrase_gym.installation import version_text

DEFAULT_URL = "http://127.0.0.1:8000"


def add_connection_options(parser: argparse.ArgumentParser, *, defaults: bool) -> None:
    parser.add_argument("--url", default=DEFAULT_URL if defaults else argparse.SUPPRESS)
    parser.add_argument(
        "--cli",
        choices=tuple(CLI_PINS),
        default=None if defaults else argparse.SUPPRESS,
        help="Pin one CLI for this process instead of the Coach provider chosen in Settings",
    )


def main() -> None:
    # The raw formatter keeps the --version line whole for scripts that read it.
    parser = argparse.ArgumentParser(
        description="Phrase Gym Coach: prepares typed text into cards",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=version_text("phrase-gym-coach"))
    add_connection_options(parser, defaults=True)
    parser.add_argument("--once", action="store_true")
    commands = parser.add_subparsers(dest="command")
    install = commands.add_parser(
        "install",
        help="Run Coach as a per-user background service with these options",
    )
    # Suppressed defaults keep options given before the command when they are not repeated after it.
    add_connection_options(install, defaults=False)
    commands.add_parser("uninstall", help="Remove the background service; Coach data stays")
    args = parser.parse_args()
    if not args.command:
        move_cached_models()
        run_coach(args.url, once=args.once, cli=args.cli)
        return
    if args.once:
        parser.error("--once applies only to Coach running in this terminal")
    try:
        if args.command == "install":
            print(install_coach_service(CoachApi(args.url).base_url, args.cli))
        else:
            print(uninstall_coach_service())
    except ValueError as error:
        parser.error(str(error))
    except ServiceError as error:
        sys.exit(f"phrase-gym-coach {args.command}: {error}")


if __name__ == "__main__":
    main()
