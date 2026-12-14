# Phase 0 implementation report

**Date:** 14 December 2026<br>
**Scope:** Host discovery, adapter identification and read-only identity probe.

## Verified on this host

- Python: 3.12.3.
- Project virtual environment: pySerial 3.5 and python-OBD 0.7.3. The global Python installation does not contain pySerial; use `.venv`.
- Kernel: Linux `7.2.15-76070215-generic` (Pop!_OS/Ubuntu 24.04 based).
- The OBDLink SX is enumerated as VID:PID `0403:6015`, manufacturer `ScanTool.net LLC`, product `OBDLink SX`, serial `113010952269`. The kernel reports `ftdi_sio` attached it as `ttyUSB0`. In the normal host context, `/dev/ttyUSB0` exists as `root:dialout` and `kdj120_diag.py ports` identifies it correctly. The host user belongs to `dialout`.
- The restricted Codex command sandbox has a private `/dev` mount that omits `/dev/ttyUSB0`; this does not indicate a missing host device node. Host-level checks must run outside that sandbox.
- This is USB-only; vehicle connection and OBD-side power are not confirmed. USB enumeration and driver registration do not establish that the OBDLink command processor is powered or responding.
- The folder is not a Git repository.

## Implemented

- `kdj120_diag.py ports` enumerates serial devices and marks the known SX USB VID:PID (`0403:6015`) without assuming a device path; `watch` reports attach/detach events.
- `kdj120_diag.py probe <port>` opens the chosen port at 115200 8-N-1 with flow control disabled, reports the pySerial version, suppresses implicit DTR/RTS changes, sends only CR and `ATI`, captures UTC and monotonic timestamps plus raw hex/ASCII, and uses bounded reads.
- The probe classifies empty, non-ASCII, ASCII prompt, and ASCII without prompt responses. It closes the port even after probe errors.
- Unit tests use fake serial ports and cover fragmented prompt responses, only the permitted commands, empty timeout, non-ASCII bytes, invalid timeout, SX USB identity matching, and connect/disconnect events.
- The earlier `test_adapter.py` and `test_serial.py` hardware probes now run only when invoked directly, so unittest discovery does not open serial ports as an import side effect.
- `adapter-recovery-guide.md` documents the current official wired SX/EX reset procedure and keeps factory reset, OBDLink firmware, and FTDI EEPROM state distinct.

## Still unknown

- Whether the adapter's diagnostic processor returns a valid identity and prompt after the official reset.
- Current adapter firmware/configuration and whether they were modified.
- Whether the OBDLink command processor responds when the adapter is connected to the vehicle; current OBD socket power/ground.
- Whether this Toyota supports any particular generic or Toyota-specific diagnostic services.

## Safest next action

From a normal host terminal, connect the adapter to the vehicle, record the ignition state, and run one `probe` with the detected port. The host already lists `/dev/ttyUSB0`; the restricted Codex sandbox cannot access it. Preserve the FTDI EEPROM configuration read-only before any reset. The official reset changes adapter state and needs the user's separate approval; firmware update and EEPROM write remain out of scope.
