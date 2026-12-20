# Release notes

## 2.0.1 · GitHub prerelease

- The Marketplace and setup buttons open the matching repository and configuration flow. [Install or migrate](README.md#install-with-marketplace) before adding the card.
- Active EQ polls check the receiver identity. The client rechecks power and, for EQ, Pure Direct before sending a change.
- The remote checks for duplicate EQ targets at the time of a press and discards stale feedback after disconnect or reconfiguration.
- The offline preview and integration tests cover these changes. Physical write tests are still pending for this release.

## 2.0.0 · Local preview

- A single Home Assistant Marketplace integration now loads the remote and receiver display. A blank address loads just the card. Providing a compatible receiver address adds EQ and individual speaker adjustments.
- The card continues to use Sony Songpal. The integration retains the previous domain, receiver identifiers and eight number targets. See [the upgrade instructions](README.md#upgrade-from-v1) before switching from a manual install.
- An open preset confirmation expires on disconnect or reconfiguration. The card ignores concurrent volume requests while one is pending. Invalid readings and ambiguous EQ matches disable adjustment.
- The local audio client checks device identity, response IDs, increments and matching channel data. It serializes polls and changes, verifies a write by reading the value and never automatically repeats a write after an uncertain response.
- Offline UI, protocol, Home Assistant lifecycle and Marketplace installation checks cover the new package.

## 1.1.0

- Added the receiver front panel, local brightness and display mode controls, and five AMP MENU categories to the dashboard handset.
- Released a standalone offline demo and manual installation instructions for the optional EQ component.
