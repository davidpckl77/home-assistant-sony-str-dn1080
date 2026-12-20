# Testing the Sony remote

The **2.0.1 stable release** passed 112 offline browser checks. The handset and receiver fit without overlap or horizontal overflow at widths of 320, 390, 710, 760, 1025 and 1440 CSS pixels. Run both Core tests on 2026.11.0 and 2026.12.2 by substituting the image tag below.

## Local checks

Use Python 3.12 or later and Node.js. The standard-library tests use a simulated receiver and a small Home Assistant test harness. They do not need a token or a live device.

```sh
node --check custom_components/sony_dn1080/www/sony-dn1080-remote.js
node --check tests/controls.js
python -B -m unittest discover -s tests -v
python -B tests/build_preview.py
```

Open `tests/controls.html` in a browser. The suite must finish with **COMPLETE** and no **FAIL** lines. This generated page tests the card from the component folder and is excluded from distribution. The [interactive demo](../Remote-preview.html) embeds the same code without the test driver. Both pages block outgoing connections.

Try the preview at narrow and wide widths. Check the standby and disconnected displays, the full volume range, AMP MENU and its back buttons, pending versus applied inputs and all eight number controls. Use the bundled simulation to test presets and failed writes without changing a real system.

## Isolated Core tests

From the repository root, run the commands below in a POSIX shell with Docker. Docker may download the official Home Assistant image on the first run. The containers have no external network and read the checkout through a read-only mount. They create temporary configurations that are discarded. No Home Assistant configuration folder, credentials, or physical receiver are required.

```sh
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,source=$PWD,target=/project,readonly" --entrypoint python \
  ghcr.io/home-assistant/home-assistant:2026.12.2 -B /project/tests/core_smoke.py
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,source=$PWD,target=/project,readonly" --entrypoint python \
  ghcr.io/home-assistant/home-assistant:2026.12.2 -B /project/tests/marketplace_check.py
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=bind,source=$PWD,target=/github/workspace,readonly" ghcr.io/home-assistant/hassfest
```

- **Core** loads a temporary integration, submits the actual setup forms, checks the served card route, exercises the eight number entities against a fake receiver, unloads entries, and loads a synthetic v1 config entry. Home Assistant normally logs a warning for custom code.
- **Marketplace** uses the Core version’s repository detection and installation logic with a local archive in place of GitHub responses. It checks a clean install, an update and an intentionally incomplete update that must restore the prior files.
- **Hassfest** validates the integration’s structure and metadata. The GitHub validation workflow also checks published repository metadata when it runs on GitHub.

These tests use private Core testing interfaces tied to the specified image version. They cannot verify a future GitHub download or every receiver firmware. Before publishing a release, check the package on a disposable Home Assistant installation when possible. After publishing, confirm that the Marketplace link offers the intended release and loads the right card file.

## Build local archives

Run `python -B tools/package.py` after rebuilding the preview and passing the tests. The script produces two ZIPs and a checksum file under `dist/`. The source ZIP contains the project and offline preview. The manual ZIP contains only the nine runtime files and their MIT license under `custom_components/sony_dn1080/`. The builder verifies every member and does not publish anything. Marketplace installs from the repository directory, so it does not depend on an uploaded ZIP.
