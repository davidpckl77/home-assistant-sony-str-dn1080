# Sony STR-DN1080 remote for Home Assistant

Control a Sony STR-DN1080 from a Home Assistant dashboard. The handset sits beside a live dot-matrix display on wide screens. On a phone, the display moves above the handset.

![Illustration of the STR-DN1080 front panel and matching remote, both showing BD/DVD](docs/front-panel.svg)

[Download ZIP](https://github.com/davidpckl77/home-assistant-sony-str-dn1080/archive/refs/heads/main.zip) · [Install the card](#install-the-card) · [Add EQ and speaker levels](#optional-eq-and-speaker-levels) · [Troubleshooting](#troubleshooting)

**Try it offline first.** Extract the ZIP and open [Remote-preview.html](Remote-preview.html) in a browser. Try **AMP MENU**, choose a different input, or press **DISPLAY MODE** on the receiver. The preview uses simulated devices and blocks network requests. Its preset values are examples.

## What you need

- A Sony STR-DN1080 accessible from Home Assistant on your local network.
- The built-in [Sony Songpal integration](https://www.home-assistant.io/integrations/songpal/) and its receiver `media_player` entity.
- Access to your Home Assistant configuration folder and dashboard settings.

The card works on its own with Songpal. The optional custom integration adds eight EQ and speaker-level controls. This project was tested with a STR-DN1080 and Home Assistant Core **2026.12.2**. The companion uses Core’s `probatio` config-flow API. Compatibility with earlier versions and other receivers is unverified.

## Install the card

### 1. Find the receiver

Open **Settings → Devices & services**. Configure **Sony Songpal** if discovered, or choose **Add integration → Sony Songpal**. Open the receiver device and copy its media player entity ID. If you have several entries for the same receiver, use the one supplied by Sony Songpal. A Cast player can lack the input and sound-field controls.

### 2. Install one JavaScript file

1. Extract the [download](https://github.com/davidpckl77/home-assistant-sony-str-dn1080/archive/refs/heads/main.zip). Copy [www/sony-dn1080-remote-1.1.0.js](www/sony-dn1080-remote-1.1.0.js) into the `www` folder beside `configuration.yaml`. On Home Assistant OS, the resulting file is `/config/www/sony-dn1080-remote-1.1.0.js`.
2. If you created `www` for the first time, restart Home Assistant once so it serves the folder. An existing `www` folder needs no restart for a card update. If installing the EQ companion too, copy its files before that restart.
3. In **Settings → Dashboards → ⋮ → Resources**, select **Add resource**. Enable Advanced mode in your profile if Resources is hidden. Choose **JavaScript module** and paste the following URL.

   ```text
   /local/sony-dn1080-remote-1.1.0.js
   ```

4. Save and refresh the browser. For a YAML-managed resource list, follow [Home Assistant’s resource guide](https://contributors.home-assistant.io/frontend/custom-ui/resources/). Register the module only once.

Keep private configuration out of `www`. Home Assistant serves those files without authentication. The card reads your entity IDs from the dashboard configuration.

### 3. Add the remote

Open an editable dashboard, choose **Edit → Add card → Manual**, and paste this [minimal card](examples/receiver.yaml). Replace `media_player.example_receiver` with the Songpal entity ID from step 1.

```yaml
type: custom:sony-dn1080-remote
entity: media_player.example_receiver
```

For a full-width view, create a **new empty dashboard**, open its raw configuration editor, paste [examples/dashboard.yaml](examples/dashboard.yaml), replace the entity ID, and save. The panel view gives the receiver and handset room to sit side by side. Keep your existing dashboards intact.

**Check the setup before operating it.** With the receiver on, compare the selected input, sound field and volume with the hardware. Opening the dashboard and browsing AMP MENU send no device commands. If the volume scale differs, check the entity before using the volume keys.

## Using the remote

| Control | Behavior |
| --- | --- |
| Power, VOL and MUTING | Control the Songpal receiver. The numeric display assumes a 0–55 range. Invalid volume readings disable both volume keys. |
| Input keys | Choose a source listed by the receiver. A source missing from Songpal’s list stays disabled. |
| AMP MENU | Opens Sound field, Equalizer, Speaker levels, Sound options and Receiver status. Use the back button inside a section to return. |
| Direction pad | Left and right preview inputs. Up and down preview sound fields. Center applies the choice. Back cancels. The front panel keeps showing the applied state. |
| 2CH / MULTI | Alternates between 2ch Stereo and Multi Ch Stereo. More modes are in AMP MENU → Sound field. |
| EQ and LEVEL | Open front and surround adjustments when the optional companion is configured. |
| OPTIONS | Sound Optimizer, Pure Direct and preset Undo. The companion supplies status for the sound options. |
| DISPLAY on the handset | Shows reported receiver and player status. |
| DISPLAY MODE and DIMMER on the panel | Cycle input, sound field and volume, or change the display brightness locally in this browser. The illustrated knobs and ports are decorative. |

**Check your stored presets before confirming one.** A preset can change the volume, source and sound field. [Party can turn on other zones](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221338.html) and [Night can start the sleep timer](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221387.html). Your receiver determines the actual settings.

### What the display reports

Home Assistant supplies the readings. The display uses [Sony’s abbreviated field names](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001273218.html) and a larger text area inspired by the [front panel](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221296.html). EQ reflects nonzero reported tone settings with Pure Direct off. S.OPT and PURE DIRECT use the companion’s status. Dolby Surround and Neural:X indicate the selected field, which may differ from the incoming codec. The card cannot mirror the physical display pixel for pixel or confirm HDMI routing, speaker outputs or the audio stream format.

## Optional EQ and speaker levels

1. Copy the entire [custom_components/sony_dn1080](custom_components/sony_dn1080) directory into your Home Assistant configuration folder under `custom_components`. Verify that `/config/custom_components/sony_dn1080/manifest.json` and `translations/en.json` are present under the same integration folder.
2. Check the configuration in **Settings → Tools → YAML** and restart Home Assistant Core when convenient. A restart temporarily interrupts automations. No YAML integration entry is required.
3. With the receiver on, go to **Settings → Devices & services → Add integration → Sony STR-DN1080 EQ**. Enter the private IPv4 address of the receiver, without a URL or port. Setup checks the model and identity.
4. Add `eq_host` to the existing Manual card configuration. Replace the placeholder with the **same receiver’s address**. The card uses this value to find the companion entities.

   ```yaml
   type: custom:sony-dn1080-remote
   entity: media_player.example_receiver
   eq_host: "REPLACE_WITH_RECEIVER_IP"
   ```

5. Save and allow up to 15 seconds for readings. A reserved DHCP address helps keep the configuration stable. If the address changes, reconfigure the integration and update `eq_host`.

| Controls | Increment |
| --- | --- |
| Front and surround bass and treble | 1 dB |
| Front left, front right, surround left and surround right trims | 0.5 dB |

The companion polls locally every 15 seconds. It checks the receiver identity, power, available channels, allowed range and increment before an adjustment. It sends one write and reads the value back. If verification fails, check the receiver before trying again. A setting can persist after uninstall. [Pure Direct bypasses EQ and Sound Optimizer](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221279.html).

The companion uses local HTTP on TCP port 10000. Use it on a trusted network. The receiver address is visible in the number entities’ `sony_host` attributes. Redact addresses, identifiers, and logs containing credentials before filing a public issue.

## Optional room and playback controls

See [examples/room.yaml](examples/room.yaml). Omit any options you do not need.

| Option | Home Assistant entities | Effect |
| --- | --- | --- |
| `jukebox` | One `media_player` | Enables transport controls for that player. Playback can start audio. |
| `tvs` | List of `media_player` IDs | Adds screens to HOME and ALL ON. |
| `lights` | List of `light` IDs | Adds lights to HOME and ALL ON. |

**ALL ON** sends a power-on request to the receiver and every listed screen and light. It appears only when room devices are configured. The optional player receives transport commands only unless you also list it in `tvs`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Custom element does not exist | Open the resource URL on your Home Assistant host. Expect JavaScript. Check the filename, module type, and duplicate resources, then reload the page. |
| Receiver says OFFLINE | Confirm the Songpal entity ID and its availability. Check that Home Assistant can reach the receiver. |
| Power-on fails in standby | Check network standby and quick startup on the receiver. See [Sony Songpal setup notes](https://www.home-assistant.io/integrations/songpal/). |
| Some inputs or modes are disabled | The card matches the default Songpal names. Renamed inputs, the source and the audio format can affect availability. |
| EQ is greyed out | Check the companion, receiver power, Pure Direct, the address in `eq_host`, and the availability of the eight number entities. |
| The receiver appears above the handset | The layout stacks when the card is 740 pixels wide or narrower. Use the full-width panel example for side-by-side placement. |

## Update or remove

Keep the working file and URL until the new card is verified. For an update, copy the new versioned file, edit the existing resource URL and refresh. To roll back, restore the previous resource URL and refresh. Companion code updates require a Core restart.

To remove the card, remove its dashboard cards first, then its resource and JavaScript file. To remove the optional companion, remove the integration entry, remove its `sony_dn1080` directory and restart Core. Leave Songpal installed if other controls depend on it.

## Offline tests

Run these from the repository root with Python 3.12 or later and Node.js.

```sh
node --check www/sony-dn1080-remote-1.1.0.js
python -m unittest discover -s tests -v
python tests/build_preview.py
```

Open the generated `tests/controls.html` in a browser. The simulated test suite ends with **COMPLETE**. The interactive [offline preview](Remote-preview.html) uses the same card source. Neither page needs a receiver or a Home Assistant token.

This is an independent community project. Sony and Home Assistant are trademarks of their respective owners.
