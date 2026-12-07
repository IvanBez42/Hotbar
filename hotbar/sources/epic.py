import asyncio
import json
from collections.abc import Generator
from gettext import gettext as _
from json import JSONDecodeError
from shlex import quote as shell_quote
from typing import cast
from urllib.parse import quote as url_quote

from gi.repository import Gio

from hotbar import cover
from hotbar.games import Game

from . import DATA, OPEN

ID, NAME = "epic", _("Epic Games")

_DATA_PATH = DATA / "com.epicgames.eglv2"


def get_games() -> Generator[Game]:
    """Installed Epic Games Launcher games."""
    installations = _installations()
    catalog = _catalog()

    app = cast(Gio.Application, Gio.Application.get_default())
    for entry in installations.values():
        # Version is used instead of complete so that games updating still show up #
        # parentInstallationId will skip addons for games #
        # e.g. Battle Royale to Fortnite #
        if not entry.get("version") or entry.get("parentInstallationId"):
            continue

        try:
            namespace = entry["namespace"]
            item_id = entry["itemId"]
            artifact_id = entry["artifactId"]
        except KeyError:
            continue

        # Tested by hand to get the app_id #
        item = catalog.get(item_id, {}).get("item", {})
        app_id = url_quote(f"{namespace}:{item_id}:{artifact_id}", safe="")
        url = f"com.epicgames.launcher://apps/{app_id}?action=launch&silent=true"

        game = Game(
            executable=f"{OPEN} {shell_quote(url)}",
            game_id=f"{ID}_{artifact_id}",
            source=ID,
            name=item.get("title") or artifact_id,
            developer=item.get("developer"),
        )

        # Cover downloading in the background #
        for image in item.get("keyImages", ()):
            if image.get("type") == "DieselGameBoxTall" and image.get("url"):
                app.create_asyncio_task(_update_cover(game, image["url"]))
                break

        yield game


# Helper function to get valid game entries#
def _installations() -> dict[str, dict]:
    """Only take the latest entry."""
    installations = {}
    with (_DATA_PATH / "installations.jsonl").open() as fp:
        for line in fp:
            try:
                entry = json.loads(line)
            except JSONDecodeError:
                continue

            if not isinstance(entry, dict):
                continue

            ident = entry.get("installationId")
            if ident:
                installations[ident] = entry

    return installations


# Helper function, to get stored files #
def _catalog() -> dict[str, dict]:
    try:
        with (_DATA_PATH / "cache" / "prod" / "catalog-cache.json").open() as fp:
            items = json.load(fp)["items"]
    except (KeyError, OSError, JSONDecodeError):
        return {}

    return items if isinstance(items, dict) else {}


# async function to load covers #
async def _update_cover(game: Game, url: str):
    game.cover = await asyncio.to_thread(cover.at_url, url)
