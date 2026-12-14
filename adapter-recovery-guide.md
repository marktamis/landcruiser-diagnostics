# OBDLink SX recovery and Linux probe

## Current findings

The official OBDLink support article covers both wired OBDLink EX and SX adapters. It says to connect the adapter to a Windows PC by USB only, run the OBDLink USB Factory Reset utility, and watch for rapid red blinking followed by steady yellow. The article then separately directs the operator to check firmware with the STN Firmware Updater. Factory reset and firmware update are distinct steps; the article does not say that reset reflashes firmware.

Sources: [Restore OBDLink wired adapter to factory settings](https://support.obdlink.com/support/solutions/articles/43000721545-restore-obdlink-wired-adapter-to-factory-settings), [Update OBDLink adapter firmware](https://support.obdlink.com/support/solutions/articles/43000705180-update-obdlink-adapter-firmware).

No reset, firmware update, or EEPROM write has been performed. The factory reset changes adapter state. Before running it, preserve current FTDI EEPROM settings with a read-only FT_Prog scan/export if available, record the USB descriptors, and obtain the user's approval for the reset. Do not write the FTDI EEPROM. Do not use the bundled software previously identified as malware.

## Official wired SX/EX factory reset procedure

When the Windows VM and adapter are available:

1. Record the adapter's USB identity and save a read-only FTDI EEPROM export if FT_Prog is available. Do not write the EEPROM.
2. Disconnect the adapter from both vehicle and PC.
3. Connect it to the Windows PC by USB only.
4. Download the **OBDLink USB Factory Reset** executable from the official OBDLink support article linked above. The article's download link points to `scantool.net`. Do not use third-party mirrors or bundled utilities.
5. Run the reset utility and record its output and LED sequence. OBDLink documents rapid red blinking followed by steady yellow.
6. Stop after the reset and report what happened. Firmware update is a separate, state-changing operation; do not start it without separate user approval. OBDLink identifies the Windows STN Firmware Updater as its SX firmware tool.
7. Reconnect in Linux and first run `python kdj120_diag.py ports`. Choose the device whose USB IDs match `0403:6015` and whose product descriptor identifies OBDLink SX.
8. With ignition state and vehicle connection recorded, run `python kdj120_diag.py probe <port>`. The probe opens at 115200 8-N-1 with software/hardware flow control disabled. It sends only a carriage return and `ATI`, records timestamped raw input/output in JSON lines, and bounds each response wait. It suppresses pySerial's implicit DTR/RTS line operations.

Do not run two serial applications against the adapter at once. This probe does not send vehicle diagnostic or actuator commands.

## Linux commands

Activate the existing environment before using the tool:

```sh
source .venv/bin/activate
python kdj120_diag.py ports
python kdj120_diag.py watch --interval 1
python kdj120_diag.py probe /dev/ttyUSB0 --timeout 2
```

The selected port is supplied on the command line; `/dev/ttyUSB0` is an example, not a fixed assumption. `watch` reports serial-device connect/disconnect events until Ctrl-C. `probe` exits successfully only when the `ATI` response is ASCII and contains an adapter prompt. It exits with status 1 for an empty, malformed, or promptless response and status 2 when the port cannot be opened or pySerial is unavailable. Raw transcript lines are printed to stdout; redirect them to a file if they need to be retained.

The host exposes `/dev/ttyUSB0` as `root:dialout`, and the host user belongs to `dialout`; the project port listing identifies the adapter. The restricted Codex command sandbox uses a private `/dev` mount and cannot see the host device node. Run the probe from a normal host terminal, not inside that sandbox. The adapter is currently only confirmed on USB, not connected to the vehicle, so record the vehicle/ignition state before probing. USB enumeration alone does not establish command-processor readiness.
