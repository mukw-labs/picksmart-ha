# Picksmart BLE Panel Test

Experimental Home Assistant integration for Picksmart double-sided 7.5-inch displays running ATC BLE OEPL v136. This is a hardware validation tool, not a finished dual-display image integration.

## Installation

Add https://github.com/mukw-labs/picksmart-ha as a custom repository in HACS, category Integration. Download the integration and restart Home Assistant. Go to Settings → Devices & services → Add integration, search for **Picksmart BLE Panel Test**, and submit the setup form. No YAML configuration is required. The action is registered once; the target Bluetooth address is provided each time the action is called.

Legacy YAML setup (`picksmart_test: {}`) is still supported, but is not required.

Uses Home Assistant Bluetooth, including compatible active Bluetooth proxies. Disconnect the ATC web uploader and pause existing image automations while testing.

## Test

In Developer Tools → Actions:

```yaml
action: picksmart_test.panel
data:
  address: "AA:BB:CC:DD:EE:FF"
  panel: read
```

Replace the address with the actual BLE address. Supported panel values: read, a, b, both. Start with read, then select a panel, observe the display, read again and send a distinct image using OpenEPaperLink. Repeat for the other panel.

| Panel | CS | CSs | BUSY | BUSYs |
|---|---|---|---|---|
| A | PD2 | None | PC0 | None |
| B | PC4 | None | PD4 | None |
| Both | PD2 | PC4 | PC0 | PD4 |

Reads the 93-byte v2 configuration with command 0011 and uses 000F to test a modified configuration. Never sends permanent save or reboot commands. Unexpected pin mappings are rejected. Acknowledgement does not prove the configuration persists or subsequent image uploads target the selected panel. Test Config may redraw the display. Timeout is inconclusive. Live HA and hardware operation are unverified.

Hardware documentation: https://github.com/mukw-labs/7.5-Doublesided-ESL-Picksmart
