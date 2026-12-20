"""Exercise Core 2026.12.2's Marketplace against a local GitHub-shaped archive.

Run in the official Core image with an isolated network and this repository
mounted read-only at /project. The only install target is a temporary directory.
No running Home Assistant, GitHub account or receiver is required.
"""

import asyncio
from base64 import b64encode
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zipfile import ZIP_DEFLATED, ZipFile

from awesomeversion import AwesomeVersion

from homeassistant.components.marketplace.base import (
    MarketplaceCommon,
    MarketplaceConfiguration,
    MarketplaceCore,
    MarketplaceManager,
    MarketplaceStatus,
    Repositories,
)
from homeassistant.components.marketplace.enums import LovelaceMode, RepositoryCategory
from homeassistant.components.marketplace.exceptions import MarketplaceError
from homeassistant.components.marketplace.repositories.base import (
    RepositoryArchive,
    valid_integration_categories,
)
from homeassistant.components.marketplace.repositories.integration import (
    IntegrationRepository,
    _check_loadable_manifest,
)
from homeassistant.const import __version__
from homeassistant.util.json import json_loads_object

REPOSITORY = "davidpckl77/home-assistant-sony-str-dn1080"
DOMAIN = "sony_dn1080"
REMOTE = f"custom_components/{DOMAIN}"
REQUIRED = {
    "LICENSE",
    "manifest.json", "__init__.py", "config_flow.py", "audio.py", "number.py",
    "translations/en.json", "www/sony-dn1080-remote.js", "brand/icon.png",
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def build_archive(root):
    """Match GitHub's single top-level folder. Omit local and hidden files."""
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for directory, folders, files in root.walk():
            folders[:] = sorted(
                name for name in folders
                if not name.startswith(".") and name not in {"__pycache__", "dist", "node_modules"}
                and not (directory / name).is_symlink()
            )
            for name in sorted(files):
                path = directory / name
                if name.startswith(".") or name.endswith(".pyc") or path.is_symlink():
                    continue
                archive.write(path, f"snapshot/{path.relative_to(root).as_posix()}")
    return buffer.getvalue()


class LocalMarketplace(MarketplaceManager):
    """Keep Core's repository handling, supplying local responses instead of HTTP."""

    def __init__(self, archive_bytes, config):
        self.payload = archive_bytes
        self.archive = RepositoryArchive(archive_bytes)
        self.hass = SimpleNamespace(async_add_executor_job=asyncio.to_thread)
        self.core = MarketplaceCore(str(config), LovelaceMode.STORAGE)
        self.configuration = MarketplaceConfiguration.from_entry(
            SimpleNamespace(data={}, options={})
        )
        self.common = MarketplaceCommon(categories=set(RepositoryCategory))
        self.status = MarketplaceStatus()
        self.repositories = Repositories()
        self.version = AwesomeVersion(__version__)
        self.githubapi = Mock()
        self.async_dispatch = Mock()

    async def async_github_api_method(self, *, repository, path, **kwargs):
        require(repository == REPOSITORY, "Unexpected repository")
        content = b64encode(self.archive.read(str(path))).decode("ascii")
        return SimpleNamespace(data=SimpleNamespace(content=content))

    async def async_download_file(self, remote, **kwargs):
        require(remote.path.startswith(f"{REPOSITORY}/"), "Unexpected download")
        if remote.path.endswith(".zip"):
            return self.payload
        path = remote.path.removeprefix(f"{REPOSITORY}/").split("/", 1)[1]
        return self.archive.read(path)


async def local_tree(repo, **kwargs):
    """Replace the GitHub tree request, leaving the category probes intact."""
    repo.tree = repo.marketplace.archive.tree
    repo.treefiles = [entry.path for entry in repo.tree]
    repo.data.default_branch = "main"
    repo.ref = "main"


def installed_files(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*") if path.is_file()
    }


async def check(root, config):
    marketplace = LocalMarketplace(build_archive(root), config)
    repo = IntegrationRepository(marketplace, REPOSITORY)
    with patch.object(IntegrationRepository, "common_update_data", local_tree):
        categories = await marketplace.async_detect_categories(REPOSITORY)
        require(categories == [RepositoryCategory.INTEGRATION], f"Detected {categories}")
        require(await repo.validate_repository(), repo.validate.errors)
    require(repo.content.path.remote == REMOTE, "Unexpected integration directory")
    require(repo.data.domain == DOMAIN, "Wrong integration domain")
    require(repo.data.config_flow and repo.data.authors, "Missing config flow or owners")
    require(not await repo.async_replaces_built_in(), "Would replace a built-in integration")
    manifest = repo.integration_manifest
    version = manifest["version"]
    require(valid_integration_categories(manifest["categories"]), "Missing category")
    raw = json_loads_object(marketplace.archive.read("hacs.json"))
    parsed = repo.repository_manifest
    require(parsed.name == raw["name"] == manifest["name"], "Inconsistent name")
    require(parsed.homeassistant == raw["homeassistant"], "Invalid minimum Core version")
    repo.data.releases = True
    repo._check_minimum_version(parsed)
    require(repo.can_install, "Incompatible with this Core release")
    print(f"PASS Core {__version__} · integration · {parsed.name} {version} "
          f"· minimum Core {parsed.homeassistant}")

    destination = config / REMOTE
    require(Path(repo.content.path.local) == destination, "Unexpected install target")
    expected = {
        path.removeprefix(f"{REMOTE}/"): marketplace.archive.read(path)
        for path in marketplace.archive.members if path.startswith(f"{REMOTE}/")
    }
    require(REQUIRED <= expected.keys(), f"Missing {REQUIRED - expected.keys()}")
    require(all(expected[name] for name in REQUIRED), "Empty required file")

    async def install():
        download = await repo._async_prepare_catalog_install(version, commit=False)
        require(Path(repo.content.path.local) == destination, "Unexpected write path")
        await repo._async_write_content(download)
        _check_loadable_manifest(destination, DOMAIN)
        require(installed_files(destination) == expected, "Installed files differ")

    await install()
    print(f"PASS Marketplace extracted {len(expected)} files and accepted manifest.json")
    repo.data.installed = True
    # Model a previous installation with a stale file and a different build.
    (destination / "old-module.py").write_text("# obsolete", encoding="utf-8")
    (destination / "www/sony-dn1080-remote.js").write_text("// older", encoding="utf-8")
    await install()
    print("PASS Upgrade replaced the previous build and removed its obsolete file")

    async def incomplete_download():
        destination.mkdir(parents=True)
        (destination / "manifest.json").write_text(
            '{"domain":"sony_dn1080"}', encoding="utf-8"
        )

    try:
        await repo._async_write_content(incomplete_download)
    except MarketplaceError as exc:
        require(
            exc.translation_key == "installed_manifest_without_version",
            f"Unexpected Marketplace error: {exc.translation_key}",
        )
    else:
        raise AssertionError("An incomplete upgrade was accepted")
    require(installed_files(destination) == expected, "Rollback did not restore all files")
    print("PASS Incomplete upgrade rejected and previous installation restored")


if __name__ == "__main__":
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "/project").resolve(strict=True)
    with TemporaryDirectory(prefix="sony-marketplace-") as temporary:
        asyncio.run(check(source, Path(temporary)))
