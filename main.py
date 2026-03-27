"""Endfield Elastic Goods Scanner - Entry Point.
This module serves as the main entry point for the application, initializing
the logging system and launching the graphical user interface.
Example:
    To run the application, execute::
        $ python main.py
"""

import argparse
import os
import sys

from src.config import config
from src.debug import run_debug_sequence, run_snapshot_mode
from src.gui import EndfieldGUI
from src.utils import logger

sys.path.append(os.path.dirname(os.path.abspath(__file__)))


def _parse_args() -> argparse.Namespace:
    """Parses command-line arguments for the application.
    :return: The parsed command-line arguments.
    :rtype: argparse.Namespace
    """
    parser = argparse.ArgumentParser(description="Endfield Elastic Goods OCR")
    parser.add_argument("--theme", choices=["light", "dark"], help="Use specific theme")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable extensive debug logging",
    )
    parser.add_argument(
        "--mode",
        choices=["interactive", "snapshot", "test"],
        default="interactive",
        help="Execution mode: interactive (default), snapshot (take one and exit), or test (automated sequence)",
    )
    parser.add_argument(
        "--target",
        choices=["main", "overlay"],
        default="main",
        help="Target for snapshot mode (default: main)",
    )
    parser.add_argument(
        "--no-capture",
        action="store_true",
        help="Disable snapshot saving during automated test sequence",
    )
    return parser.parse_args()


def main() -> None:
    """Initializes and runs the main GUI application.
    This function sets up the EndfieldGUI instance and handles any critical
    exceptions that might occur during the application lifecycle.
    """
    args = _parse_args()
    logger.info("Starting Endfield Elastic Goods OCR...")
    if args.debug:
        logger.setLevel("DEBUG")
        from src.utils import enable_file_logging

        enable_file_logging(logger)
        logger.info("DEBUG LOGGING ENABLED")
        config.DEBUG_MODE = True
    try:
        app = EndfieldGUI(theme_override=args.theme)
        if args.mode == "interactive":
            app.run()
        elif args.mode == "snapshot":
            logger.info(f"Running in snapshot mode (Target: {args.target})...")
            run_snapshot_mode(app, target=args.target)
        elif args.mode == "test":
            logger.info("Running in automated test sequence...")
            run_debug_sequence(app, capture=not args.no_capture)
    except Exception as e:
        logger.error(f"Critical application error: {e}", exc_info=True)


if __name__ == "__main__":
    main()
