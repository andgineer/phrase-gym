import argparse

from phrase_gym.coach.routing import CLI_PINS
from phrase_gym.coach.worker import run_coach


def main() -> None:
    parser = argparse.ArgumentParser(description="Phrase Gym Coach: prepares typed text into cards")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--once", action="store_true")
    parser.add_argument(
        "--cli",
        choices=tuple(CLI_PINS),
        help="Pin one CLI for this process instead of the Coach provider chosen in Settings",
    )
    commands = parser.add_subparsers(dest="command")
    for name in ("install", "uninstall"):
        commands.add_parser(name, help="Planned background service command; not available yet")
    args = parser.parse_args()
    if args.command:
        parser.error(f"{args.command} is not available yet")
    run_coach(args.url, once=args.once, cli=args.cli)


if __name__ == "__main__":
    main()
