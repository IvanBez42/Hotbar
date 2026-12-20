# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: Copyright 2023 Geoffrey Coulaud
# SPDX-FileCopyrightText: Copyright 2022-2026 kramo

import itertools
import logging
import re
import struct
from collections import defaultdict
from collections.abc import Generator, Sequence
from contextlib import suppress
from gettext import gettext as _
from os import SEEK_CUR
from pathlib import Path
from typing import Any, BinaryIO, NamedTuple, Self, cast

from gi.repository import Gdk

from hotbar import cover
from hotbar.games import Game

from . import DATA, FLATPAK

ID, NAME = "steam", _("Steam")

_DATA_PATHS = (
    Path.home() / ".steam" / "steam",
    DATA / "Steam",
    FLATPAK / "com.valvesoftware.Steam" / "data" / "Steam",
)

_MANIFEST_INSTALLED_MASK = 4
_RELEVANT_TYPES = "game", "demo", "mod"
_CAPSULE_NAMES = "library_600x900.jpg", "library_capsule.jpg", "capsule_231x87.jpg"
_CAPSULE_KEYS = ("library_assets_full", "library_capsule", "image"), ("small_capsule",)
_APPINFO_MAGIC = b")DV\x07"
_SHARD_MAGIC = b"*DV\x07"
_SHARD_HEADER = struct.Struct("<11I")
_SHARD_ENTRY = struct.Struct("<3I68x")
_SHARD_HASH_SIZE = 20
_VDF_TYPES = {
    b"\x00": lambda fp, table: dict(_load_binary_vdf(fp, table)),
    b"\x01": lambda fp, _: _read_string(fp),
    b"\x02": lambda fp, _: struct.unpack("<i", fp.read(4))[0],
    b"\x03": lambda fp, _: struct.unpack("<f", fp.read(4))[0],
    b"\x04": lambda fp, _: struct.unpack("<i", fp.read(4))[0],
    b"\x05": lambda fp, _: _read_string(fp, wide=True),
    b"\x06": lambda fp, _: struct.unpack("<i", fp.read(4))[0],
    b"\x07": lambda fp, _: struct.unpack("<Q", fp.read(8))[0],
    b"\x0a": lambda fp, _: struct.unpack("<q", fp.read(8))[0],
}

_logger = logging.getLogger(__name__)


class _App(NamedTuple):
    name: str
    appid: str
    stateflags: str | None = None
    lastplayed: str | None = None

    @classmethod
    def from_manifest(cls, path: Path) -> Self:
        data = path.read_text("utf-8", "replace")
        try:
            return cls(
                *(
                    m.group(1)
                    if (m := re.search(rf'"{field}"\s+"(.*?)"\n', data, re.IGNORECASE))
                    else cls._field_defaults[field]
                    for field in cls._fields
                )
            )
        except KeyError as e:
            raise ValueError from e


class _AppInfo(NamedTuple):
    type: str | None = None
    developer: str | None = None
    capsule: str | None = None

    @classmethod
    def from_vdf(cls, fp: BinaryIO, key_table: Sequence[str]) -> Self:
        try:
            common = dict(_load_binary_vdf(fp, key_table))["appinfo"]["common"]
        except (SyntaxError, TypeError, KeyError):
            return cls()

        try:
            developer = ", ".join(
                association["name"]
                for association in common["associations"].values()
                if association.get("type") == "developer"
            )
        except (TypeError, AttributeError, KeyError):
            developer = None

        capsule = None
        for keys in _CAPSULE_KEYS:
            value = common
            with suppress(AttributeError, KeyError):
                for key in keys:
                    value = value.get(key)

                capsule = value.get("english", value.popitem()[1])
                break

        return cls(common.get("type"), developer, capsule)


def get_games() -> Generator[Game]:
    """Installed Steam games."""
    appcache = _data_dir() / "appcache"
    librarycache = appcache / "librarycache"
    appinfo = defaultdict(_AppInfo, _load_appinfo(appcache))

    appids = set()
    for manifest in _manifests():
        try:
            name, appid, stateflags, lastplayed = _App.from_manifest(manifest)
        except ValueError:
            continue

        duplicate = appid in appids
        installed = (
            int(stateflags) & _MANIFEST_INSTALLED_MASK
            if stateflags and stateflags.isdigit()
            else True
        )

        if duplicate or not installed:
            continue

        type_, developer, capsule = appinfo[appid]
        if type_ and (type_.lower() not in _RELEVANT_TYPES):
            continue

        appids.add(appid)
        yield Game(
            executable=f"{_launcher()} steam://rungameid/{appid}",
            game_id=f"{ID}_{appid}",
            source=ID,
            last_played=int(lastplayed) if lastplayed and lastplayed.isdigit() else 0,
            name=name,
            developer=developer,
            cover=_find_cover(librarycache / appid, capsule),
        )


def _load_appinfo(appcache: Path) -> Generator[tuple[str, _AppInfo]]:
    if (shards := appcache / "appinfo").is_dir():
        yield from _parse_appinfo_shards(shards)
        return

    with (appcache / "appinfo.vdf").open("rb") as fp:
        yield from _parse_appinfo_vdf(fp)


def _data_dir() -> Path:
    for path in _DATA_PATHS:
        if path.is_dir():
            return path

    raise FileNotFoundError


def _launcher() -> str:
    """Add silent flag to Steam"""
    if _data_dir() == FLATPAK / "com.valvesoftware.Steam" / "data" / "Steam":
        return "flatpak run com.valvesoftware.Steam -silent"

    return "steam -silent"


def _library_folders() -> Generator[Path]:
    vdf = _data_dir() / "steamapps" / "libraryfolders.vdf"
    return (
        steamapps
        for folder in re.findall(
            r'"path"\s+"(.*?)"\n',
            vdf.read_text("utf-8", "replace"),
            re.IGNORECASE,
        )
        if (steamapps := Path(folder) / "steamapps").is_dir()
    )


def _manifests() -> Generator[Path]:
    return (
        manifest
        for folder in _library_folders()
        for manifest in folder.glob("appmanifest_*.acf")
        if manifest.is_file()
    )


def _parse_appinfo_vdf(fp: BinaryIO) -> Generator[tuple[str, _AppInfo]]:
    if fp.read(4) != _APPINFO_MAGIC:
        _logger.warning("Magic number mismatch, parsing appinfo.vdf will likely fail.")

    fp.seek(4, SEEK_CUR)
    table_offset = struct.unpack("q", fp.read(8))[0]
    offset = fp.tell()
    fp.seek(table_offset)
    table = tuple(_read_string(fp) for _ in range(struct.unpack("<I", fp.read(4))[0]))

    fp.seek(offset)
    while appid := struct.unpack("<I", fp.read(4))[0]:
        fp.seek(64, SEEK_CUR)
        yield str(appid), _AppInfo.from_vdf(fp, table)


# https://github.com/SteamDatabase/SteamAppInfo
def _parse_appinfo_shards(directory: Path) -> Generator[tuple[str, _AppInfo]]:
    for shard in directory.glob("appinfo_*.vdf"):
        with shard.open("rb") as fp:
            header = fp.read(_SHARD_HEADER.size)
            if header[:4] != _SHARD_MAGIC:
                _logger.warning(
                    "Magic number mismatch, parsing %s will likely fail.", shard.name
                )

            index_size, string_count, table_size = _SHARD_HEADER.unpack(header)[5:8]
            index = tuple(_SHARD_ENTRY.iter_unpack(fp.read(index_size)))
            table = tuple(_read_string(fp) for _ in range(string_count))

            data_start = _SHARD_HEADER.size + index_size + table_size
            for appid, offset, _ in index:
                fp.seek(data_start + offset + _SHARD_HASH_SIZE)
                yield str(appid), _AppInfo.from_vdf(fp, table)


def _load_binary_vdf(
    fp: BinaryIO, key_table: Sequence[str]
) -> Generator[tuple[str, Any]]:
    for type_ in iter(lambda: fp.read(1), b"\x08"):
        try:
            key = key_table[cast(int, struct.unpack("<i", fp.read(4))[0])]
            yield key, _VDF_TYPES[type_](fp, key_table)
        except (IndexError, KeyError) as e:
            raise SyntaxError from e


def _read_string(fp: BinaryIO, *, wide: bool = False) -> str:
    size, encoding = (2, "utf-16") if wide else (1, "utf-8")

    string = b""
    for char in iter(lambda: fp.read(size), b"\x00" * size):
        if char == b"":
            raise SyntaxError

        string += char

    return string.decode(encoding, "replace")


def _find_cover(path: Path, capsule: str | None = None) -> Gdk.Paintable | None:
    paths = [*itertools.chain.from_iterable(path.rglob(p) for p in _CAPSULE_NAMES)]
    if capsule:
        paths.insert(0, path / capsule)

    for p in paths:
        if c := cover.at_path(p):
            return c

    return None
