"""Find the ATLAS checkout: the folder with the Compose file, the settings and the keys.

This module imports no other ATLAS module, so each of them can use it.
"""

import os
from typing import Optional


class NoCheckout(Exception):
    """No ATLAS checkout belongs to this command. The message tells the user what to set."""


def _is_checkout(folder: str) -> bool:
    # The same two paths as in scripts/atlas-bootstrap.sh: many projects have a docker-compose.yml.
    return (os.path.isfile(os.path.join(folder, "docker-compose.yml"))
            and os.path.isdir(os.path.join(folder, "services", "proxy")))


def checkout_root(start: str) -> Optional[str]:
    """The nearest checkout that contains start."""
    cur = os.path.abspath(start)
    while True:
        if _is_checkout(cur):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def atlas_root() -> str:
    """The checkout that holds this package, else the one that ATLAS_ROOT names.

    The working folder has no effect, so a command cannot read the settings or
    start the services of a project that the user only happens to be in.
    """
    package_parent = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if _is_checkout(package_parent):
        return package_parent
    setting = os.environ.get("ATLAS_ROOT", "")
    if os.path.isabs(setting) and _is_checkout(setting):
        return setting
    raise NoCheckout(
        "no ATLAS checkout found. Set ATLAS_ROOT to the absolute path of your ATLAS checkout, "
        "for example: export ATLAS_ROOT=\"$HOME/ATLAS\". "
        "The checkout must hold the file docker-compose.yml and the folder services/proxy.")
