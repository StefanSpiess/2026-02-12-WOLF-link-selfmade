#!/usr/bin/env python
"""
CLI command to look up WOLF_SYSTEM_ID and WOLF_GATEWAY_ID.

Needs only WOLF_USERNAME and WOLF_PASSWORD (in .env or the environment).
"""

import logging
import sys

from dotenv import load_dotenv

from wolf_smartset.client import WolfLogger, WolfLoginError

logging.basicConfig(level=logging.WARNING, format="%(levelname)s - %(message)s")
load_dotenv()


def main():
    """Main entry point for wolf-systems CLI command"""
    try:
        wolf = WolfLogger(require_system=False)
        wolf.init_portal()
        systems = wolf.get_system_list()
    except (ValueError, WolfLoginError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)

    if not systems:
        print("No systems found for this Smartset account.")
        sys.exit(1)

    print(f"{'WOLF_SYSTEM_ID':<16}{'WOLF_GATEWAY_ID':<17}Name")
    for system in systems:
        print(f"{system.get('Id', '?')!s:<16}{system.get('GatewayId', '?')!s:<17}"
              f"{system.get('Name', '')}")
    print("\nPut the two numbers into your .env file.")


if __name__ == "__main__":
    main()
