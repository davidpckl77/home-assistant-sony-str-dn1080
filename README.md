# Sony STR-DN1080 Remote for Home Assistant

Control your STR-DN1080 from a dashboard handset with a live front-panel display. The card works with Sony Songpal and can add eight optional equalizer and speaker-level controls.

<!-- ha-marketplace:exclude-start -->
| 1. Install from Marketplace | 2. Set up the integration |
| --- | --- |
| [![Open Sony in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=davidpckl77&repository=home-assistant-sony-str-dn1080&category=integration) | [![Add Sony STR-DN1080 Remote to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=sony_dn1080) |

**[2.0.1 prerelease](https://github.com/davidpckl77/home-assistant-sony-str-dn1080/releases/tag/2.0.1)** · Home Assistant 2026.11.0 or newer · [Offline demo](#try-it-offline) · [Manual installation](#manual-installation) · [Release notes](CHANGELOG.md)

The first button opens the repository for review. Select **Install** in your own Home Assistant. Use the second button after installation if setup doesn’t open automatically. If your browser asks for your Home Assistant address, enter the URL you normally use to open it.
<!-- ha-marketplace:exclude-end -->

![Illustration of the Sony receiver and remote showing BD/DVD](docs/front-panel.svg)

**Existing users** should follow [Upgrade from v1](#upgrade-from-v1) before replacing anything. **The installed Sony card controls real equipment.** Keep playback stopped and confirm the receiver is at a safe volume before issuing a command.

## Try it offline

Download the [source archive](https://github.com/davidpckl77/home-assistant-sony-str-dn1080/archive/refs/tags/2.0.1.zip), extract it and open [Remote-preview.html](Remote-preview.html) in a browser. Try **AMP MENU** or **DISPLAY MODE**. The demo uses simulated devices and blocks network connections.

## Install with Marketplace

1. In **Settings → Devices & services → Add integration**, set up [Sony Songpal](https://www.home-assistant.io/integrations/songpal/) for your receiver. Choose the Sony Songpal player if a Cast player also appears. In the **Entities** tab, open that media player and copy its entity ID.
2. Open **Settings → Marketplace**. Review the community software notice. Adding a custom repository requires [connecting GitHub](https://www.home-assistant.io/integrations/marketplace/#connecting-github). This prerelease is distributed by link.
3. Use the Marketplace button above or select **Add from link**, paste the URL below and choose **Integration** if asked. The integration includes the dashboard card.

   ```text
   https://github.com/davidpckl77/home-assistant-sony-str-dn1080
   ```

4. On the repository page, use **⋮ → Install another version** to select **2.0.1** if the normal install dialog doesn’t offer it. Enable **Include pre-releases** if you want future test updates. Review the version and select **Install**. If this version is missing, use [manual installation](#manual-installation).
5. Follow any restart prompt. If setup opens automatically, continue there. Otherwise use the second button above or the steps below. The card registers itself when the integration loads. Skip manual JavaScript resource registration.

## Set up the integration

Open **Settings → Devices & services → Add integration → Sony STR-DN1080 Remote**. You can also [open setup in Home Assistant](https://my.home-assistant.io/redirect/config_flow_start/?domain=sony_dn1080). Choose one option.

| Receiver IP address | Result |
| --- | --- |
| Leave it blank | Loads the card only. Use your existing Sony Songpal entity. |
| Enter the receiver’s private IPv4 address | Loads the card and checks the receiver model and identity before exposing EQ and speaker controls. Enter just the IP, without a protocol or port. |

If you set up the card alone, you can add EQ later via **Add entry** with the receiver address. Keep at least one working entry enabled. **Reload the browser** after setup so Home Assistant loads the new card.

## Add the remote to a dashboard

On a dashboard you can edit, choose **Edit dashboard → Add card → Manual** and paste this [minimal example](examples/receiver.yaml). Replace the example entity ID with your receiver’s Songpal ID.

```yaml
type: custom:sony-dn1080-remote
entity: media_player.example_receiver
```

With an EQ entry, add `eq_host` using the **same receiver’s IP address**. The Songpal entity and EQ host are independent targets. Check both before adjusting any settings.

```yaml
type: custom:sony-dn1080-remote
entity: media_player.example_receiver
eq_host: "REPLACE_WITH_RECEIVER_IP"
```

For a full-width view, create a **new empty dashboard**, open its raw configuration editor, paste [examples/dashboard.yaml](examples/dashboard.yaml), change the example entity ID, add `eq_host` under `entity` if needed, and save. The card adapts to the available width.

### Check the installation

Confirm that the remote and display both appear. With playback stopped and the receiver already on at a safe volume, compare the input, sound field and volume with the hardware. Press **DISPLAY MODE** to cycle the readout. Open **AMP MENU**, then go back without selecting a new value. Opening the dashboard and navigating AMP MENU send no receiver commands. Allow up to 15 seconds for the eight numbers to update. For a changed IP, reconfigure the same integration entry and update the card’s `eq_host`.

## Upgrade from v1

The same steps apply if you tested the standalone 2.0.0 script. The [v1 files](https://github.com/davidpckl77/home-assistant-sony-str-dn1080/tree/9f64421718c952f02855be74f8a8c79ab635e05e) remain available.

1. Keep a copy of your previous dashboard configuration, resource URL, JavaScript file and any `custom_components/sony_dn1080` folder. Record your working receiver entity ID and EQ host.
2. Install v2 through Marketplace or use the manual method below. If Marketplace reports an existing unmanaged directory, move your backed-up v1 folder **outside** `custom_components` before retrying. Keep the existing EQ config entry. V2 recognizes its domain, hardware identifier and number IDs.
3. After installation, remove the **old Sony JavaScript resource registration** from **Settings → Dashboards → ⋮ → Resources** or from the YAML resource list you manage. Typical older paths include `/local/sony-dn1080-remote-1.1.0.js` and `/local/sony-dn1080-remote-2.0.0.js`. Keep the old file for rollback. Loading two versions under the same card name can leave the first one active.
4. Restart Core if replacing loaded Python code or if prompted. If you already have a working EQ entry, it loads the card. Otherwise, add an entry as shown above. Refresh the browser. Keep your existing `custom:sony-dn1080-remote` card and its settings.

### Manual installation

Download [Sony-STR-DN1080-2.0.1-manual.zip](https://github.com/davidpckl77/home-assistant-sony-str-dn1080/releases/download/2.0.1/Sony-STR-DN1080-2.0.1-manual.zip) from the release. Extract it locally and copy only `custom_components/sony_dn1080` to the same path under your Home Assistant configuration folder. The files should include `/config/custom_components/sony_dn1080/manifest.json` and `/config/custom_components/sony_dn1080/www/sony-dn1080-remote.js`. Check the configuration under **Tools → YAML → Check configuration** and restart Home Assistant Core at a convenient time. Complete [setup](#set-up-the-integration). No changes to `configuration.yaml` or extra resources are required.

## Using the remote

| Control | Behavior |
| --- | --- |
| Power, VOL and MUTING | Control the Songpal receiver. The numeric display assumes a 0–55 range. Invalid volume readings disable both volume keys. |
| Input keys | Choose a source listed by the receiver. A source missing from Songpal’s list stays disabled. |
| AMP MENU | Opens Sound field, Equalizer, Speaker levels, Sound options and Receiver status. Use the back button inside a section to return. |
| Direction pad | Left and right preview inputs. Up and down preview sound fields. Center applies the choice. Back cancels. The front panel keeps showing the applied state. |
| 2CH / MULTI | Alternates between 2ch Stereo and Multi Ch Stereo. More modes are in AMP MENU → Sound field. |
| EQ and LEVEL | Open front and surround adjustments when the integration has an EQ entry and the card has an `eq_host`. |
| OPTIONS | Sound Optimizer, Pure Direct and preset Undo. The EQ entry supplies status for the sound options. |
| DISPLAY on the handset | Shows reported receiver and player status. |
| DISPLAY MODE and DIMMER on the panel | Cycle input, sound field and volume, or change the display brightness locally in this browser. The illustrated knobs and ports are decorative. |

**Check your stored presets before confirming one.** A preset can change the volume, source and sound field. [Party can turn on other zones](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221338.html) and [Night can start the sleep timer](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221387.html). Your receiver determines the actual settings.

### What the display reports

Home Assistant supplies the readings. The display uses [Sony’s abbreviated field names](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001273218.html) and a larger text area inspired by the [front panel](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221296.html). EQ reflects nonzero reported tone settings with Pure Direct off. S.OPT and PURE DIRECT use the EQ entry’s status. Dolby Surround and Neural:X indicate the selected field, which may differ from the incoming codec. The card cannot mirror the physical display pixel for pixel or confirm HDMI routing, speaker outputs or the audio stream format.

## Optional EQ and speaker levels

| Controls | Increment |
| --- | --- |
| Front and surround bass and treble | 1 dB |
| Front left, front right, surround left and surround right trims | 0.5 dB |

An EQ entry polls locally every 15 seconds. Active polls confirm that the address still belongs to the selected receiver. It checks the receiver identity, power, available channels, allowed range and increment before an adjustment. It sends one write and reads the value back. If verification fails, check the receiver before trying again. A setting can persist after uninstall. [Pure Direct bypasses EQ and Sound Optimizer](https://helpguide.sony.net/ha/strdn108/v1/en/contents/TP0001221279.html).

An EQ entry uses local HTTP on TCP port 10000. Use it on a trusted network. The receiver address is visible in the number entities’ `sony_host` attributes. Redact addresses, identifiers, and logs containing credentials before filing a public issue.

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
| Custom element does not exist | Verify at least one **Sony STR-DN1080 Remote** entry loaded successfully. Refresh the page. In a manual installation, check the nested `www` directory. |
| Old display or menu | Remove any duplicate v1 resource registration and fully reload the browser or reset the Companion app frontend cache. |
| Receiver says OFFLINE | Check the Songpal entity ID, the receiver’s availability, and Home Assistant’s connection. |
| Power-on fails in standby | Check network standby and quick startup on the receiver. See [Sony Songpal setup notes](https://www.home-assistant.io/integrations/songpal/). |
| Some inputs or modes are disabled | The card matches the default Songpal names. Renamed inputs, the source, and the audio format can affect availability. |
| EQ controls are disabled | Confirm that the EQ entry and card use the same IP. Check receiver power, Pure Direct and the eight number entities. Ambiguous targets and invalid readings disable the affected controls. |
| The receiver is above the remote | The layout stacks when the card is 740 pixels wide or narrower. Use the panel example for side-by-side placement. |

## Updates, removal and rollback

Use **Settings → Updates** for Marketplace updates. Follow restart prompts and refresh the browser. Uninstalling or disabling the last working entry removes the card module on the next page load. Before removing the integration, check all dashboards and automations that use it.

To roll back to a manual v1 installation, keep a backup of v2 and your configuration, restore the previous integration folder and original resource registration, restart Core and reload the page. A card-only v2 entry did not exist in v1. Remove that entry before downgrading, keeping receiver EQ entries. Removing software cannot restore audio settings changed on the receiver.

See the [test guide](docs/TESTING.md) for offline checks. This is an independent community project. Sony and Home Assistant are trademarks of their respective owners.

## License

[MIT License](LICENSE) · Copyright © 2026 davidpckl77.
