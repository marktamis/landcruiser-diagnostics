# KDJ120 Diagnostic Assistant
## Coding-agent handoff

**Status:** Initial project handoff; discovery and implementation planning<br>
**Target vehicle:** 2004 Toyota Land Cruiser KDJ120, automatic transmission<br>
**Primary host:** Pop!_OS (Ubuntu 24.04-based), Linux laptop<br>
**Diagnostic adapter:** OBDLink SX, USB, FTDI FT230X-family interface<br>
**Prepared:** 12 December 2026

---

## 1. Mission

Build a reusable, local-first diagnostic application for the KDJ120 that can communicate with an OBDLink SX from Linux, collect reliable diagnostic evidence, and make that evidence available to ChatGPT for interpretation.

The diagnostic engine must work independently of ChatGPT. ChatGPT is an optional analysis and user-interface layer, not a runtime dependency.

The first objective is not to diagnose a particular vehicle fault. It is to establish a trustworthy communications path, identify which diagnostic capabilities are actually available on this vehicle, and provide safe, repeatable access to them.

The project may eventually be useful to other Toyota owners and other ELM327/OBDLink-compatible vehicles, so avoid hard-coding assumptions about one vehicle wherever a capability can be discovered or configured.

## 2. User and environment

Known environment:

- Linux laptop running Pop!_OS, based on Ubuntu 24.04.
- User prefers Linux-native tooling.
- A Windows 11 VMware Workstation 25 VM exists on an external SSD, but may not be available when working at the vehicle.
- Python and `pySerial` are available or have been installed during the investigation.
- User can run terminal commands and Python scripts.
- Upload bandwidth/availability may be limited; do not make photos a prerequisite.

Vehicle:

- 2004 Toyota Land Cruiser KDJ120.
- Automatic transmission.
- Diagnostic connector location: beneath a panel; user has already located it.
- Exact production date, engine ECU variant, market specification and installed ECU capabilities have not yet been established. Do not infer them.

## 3. Adapter identification and current evidence

The adapter is identified by its USB descriptors as:

| Property | Observed value |
|---|---|
| Manufacturer string | `ScanTool.net LLC` |
| Product string | `OBDLink SX` |
| USB VID:PID | `0403:6015` |
| Serial number | `113010952269` |
| USB interface | FTDI, FT230X-family / X-Series MTP |
| Linux device | `/dev/ttyUSB0` |
| Linux description | `OBDLink SX - OBDLink SX` |
| USB driver | `ftdi_sio` / standard Linux FTDI serial path (verify at runtime) |

The adapter's FTDI descriptors are consistent with an OBDLink SX. This does **not** prove that the diagnostic processor firmware or configuration is original or healthy.

The adapter was originally supplied with Windows software that the user found to contain malware. **Do not install, execute, or recommend that bundled software.** Use official manufacturer utilities and independently verified sources only.

### Linux access already verified

`python3 -m serial.tools.list_ports -v` returned:

```text
/dev/ttyUSB0
    desc: OBDLink SX - OBDLink SX
    hwid: USB VID:PID=0403:6015 SER=113010952269 LOCATION=3-1
```

Device permissions:

```text
crw-rw---- 1 root dialout ... /dev/ttyUSB0
```

The user's groups include `dialout`, so ordinary access should work without `sudo`.

Additional checks:

- `ModemManager` reported `inactive`.
- `sudo fuser -v /dev/ttyUSB0` returned no output.
- `sudo dmesg ...` was initially blocked without `sudo`; this is an ordinary kernel-log permission restriction.
- `lsusb -v -d 0403:6015` showed the manufacturer/product/serial strings above, one vendor-specific interface, bulk IN/OUT endpoints, and a bus-powered USB interface with a 90 mA USB descriptor value.

### Vehicle power indication

With the adapter plugged into the KDJ120 and ignition ON (dashboard warning lights illuminated), the adapter's LED was observed to be **green**.

This is evidence that the adapter is receiving some vehicle-side power, but it does not prove that all internal power rails or the diagnostic processor are operating correctly. No multimeter was available at the vehicle, so OBD socket voltage has not been measured.

### Serial communication results

The documented default for the USB OBDLink SX is understood to be 115200 baud, 8 data bits, no parity, one stop bit (8-N-1). The expected ELM-compatible startup identification is typically `ELM327 v1.4b` followed by a `>` prompt. Confirm exact behaviour against current official SX documentation before relying on it.

The following tests were run with the vehicle connected and ignition ON:

- At 9600, 19200, 38400 and 57600 baud: no response.
- At 115200 baud: non-ASCII / apparently corrupted bytes.
- At 230400 baud: non-ASCII / apparently corrupted bytes.
- Sending `CR`, `ATI`, `ATZ`, and `AT@1` produced bytes such as:
  - `ed`
  - `7d 57 6d ed`
  - `7d 57 59 ed`
  - `7d 67 7f bd ff`
  - `ff ef ff ff`

No valid ELM/OBDLink response has yet been obtained.

Similar garbage output was observed in Windows 11 using the FTDI COM3 port. That makes a Linux-only driver issue less likely, but does not establish the root cause.

Important diagnostic correction: USB enumeration while the adapter is not plugged into the car only proves the FTDI USB bridge is powered. The OBD diagnostic electronics also depend on vehicle power. Earlier USB-only serial tests were therefore inconclusive.

### Working hypotheses (not conclusions)

Investigate in this order, without prematurely deciding the adapter is faulty:

1. Incorrect or modified OBDLink configuration / UART settings.
2. Diagnostic processor not starting correctly despite the green LED.
3. Adapter firmware or hardware fault.
4. USB serial driver / line-control interaction (less likely, but testable).
5. Vehicle-side power or ground issue at the OBD socket.
6. Less likely: a protocol mismatch. Vehicle protocol selection cannot explain invalid replies to local adapter commands such as `ATI`.

The user suspects the supplied Chinese software may have modified the adapter to run its own code. This is plausible but unproven. Distinguish:
- FTDI EEPROM configuration (USB identity, interface settings and descriptors);
- OBDLink diagnostic processor firmware;
- OBDLink persistent configuration / settings.

Do not claim that a factory reset necessarily reflashes firmware. A reset may only restore settings. Confirm what the official utility actually does.

## 4. Immediate next steps: adapter recovery and communications

The coding agent should begin with a short, evidence-led recovery checklist.

### 4.1 Preserve current state

Before any reset or programming:

- Save a read-only FTDI EEPROM dump/configuration using FT_Prog on Windows, if available.
- Record all FTDI descriptor fields and the current device serial.
- Do not write to the FTDI EEPROM.
- Record adapter LED behaviour with USB-only and vehicle-connected power, if observable.
- Record Linux kernel/driver versions and `dmesg` attach messages.

The user previously used FT_Prog's **Scan and Parse** function. No intentional EEPROM write is known to have been performed. The user was advised not to write the EEPROM.

### 4.2 Official OBDLink recovery

When the user's Windows VM is available (it resides on an external SSD), investigate the official OBDLink USB Factory Reset utility for SX/EX.

- Verify the utility is genuinely hosted by OBDLink/ScanTool, not a third-party mirror.
- Verify current supported adapter models and exact reset behaviour.
- Use USB-only or vehicle-connected power exactly as the official instructions require.
- Record LED indications and utility output.
- Do not use the suspicious bundled software.
- Do not flash firmware or write EEPROM unless an official procedure specifically requires it and the user approves.

After reset, return to Linux and repeat a minimal serial test at the documented default settings.

### 4.3 Minimal serial probe

Build a small diagnostic probe that:

- Opens `/dev/ttyUSB0` at 115200, 8-N-1.
- Disables software and hardware flow control.
- Logs pySerial version, port settings and exceptions.
- Does not silently toggle DTR/RTS. Make line-state tests explicit and separately selectable.
- Captures raw bytes and hex, with monotonic timestamps.
- Uses bounded timeouts.
- Does not assume a startup banner will still be present after opening the port.
- Sends only a carriage return and then `ATI` initially.
- Distinguishes empty response, valid ASCII response, prompt, and non-ASCII response.
- Never sends vehicle diagnostic or actuator commands during adapter bring-up.

Do not run two serial programs against the same port concurrently.

### 4.4 Electrical checks when equipment is available

If communication remains invalid:

- Measure OBD socket pin 16 relative to pin 4 and pin 5; expected supply is approximately vehicle battery voltage.
- Check pin 4 and pin 5 grounds.
- Avoid bridging pins or probing in a way that could short adjacent terminals.
- Compare adapter LED behaviour with USB-only and vehicle-connected states.
- If power/ground is correct, consider testing with a known-good compatible OBDLink or another vehicle before condemning the Toyota ECU or the adapter.

## 5. Product goals and scope

### Phase 0 — Establish a trustworthy adapter connection

Deliverables:

- Linux adapter discovery command.
- Adapter/serial health report.
- Raw serial transcript capture.
- Reliable ELM-compatible identification and prompt handling.
- Clear error categories and troubleshooting guidance.

Acceptance criteria:

- Correct adapter port is identified without hard-coding `/dev/ttyUSB0`.
- The tool detects disconnect/reconnect.
- A valid adapter identity response is captured repeatedly.
- Raw input/output bytes are preserved for debugging.
- Timeouts and malformed responses are reported explicitly.
- No vehicle-side commands are issued until the adapter responds correctly.

### Phase 1 — Generic OBD-II read-only diagnostics

Once adapter communications work:

- Query adapter identity and current protocol.
- Ask the adapter to describe the detected protocol (for example `ATDP` / `ATDPN`, if supported).
- Use protocol auto-detection only where supported and document the result.
- Query supported PIDs before requesting live data.
- Read generic emissions-related diagnostic trouble codes (Mode 03).
- Read pending codes (Mode 07) and permanent codes (Mode 0A), where supported.
- Read freeze-frame data (Mode 02), where supported.
- Read readiness monitors and MIL status.
- Read selected live PIDs only when the ECU reports support.

Potential live values include engine RPM, coolant temperature, vehicle speed, calculated load, intake temperature, MAF, fuel trims and oxygen-sensor data, but only where supported.

Acceptance criteria:

- Every requested PID is checked against the ECU's supported-PID bitmap.
- Unsupported values are never presented as zero.
- Raw responses are stored alongside decoded values.
- Units, scaling, timestamps and ECU/source identifiers are recorded.
- All operations in this phase are read-only.

### Phase 2 — Toyota-specific diagnostic research

Generic OBD-II is not equivalent to full Toyota diagnostics. It generally focuses on legislated emissions data and may not expose ABS, SRS, transmission, body, immobiliser or other manufacturer-specific modules.

Research and implement Toyota-specific diagnostics only after identifying:

- Exact KDJ120 production date / model code / market.
- Engine and ECU identifiers from reliable vehicle evidence.
- Which diagnostic connector pins and protocols are used for each ECU.
- Whether the OBDLink SX supports the required electrical and protocol features.
- Whether an additional interface is needed for Toyota-specific systems.

Do not assume a particular Toyota protocol solely from model year or engine family. Verify against credible technical documentation and observed ECU responses.

Potential future modules, subject to verified support:

- Engine ECU manufacturer-specific data and tests.
- Automatic transmission ECU.
- ABS/VSC.
- SRS/airbag.
- Body and chassis systems.

Start with passive/read-only identification and data retrieval. Do not implement actuator tests, adaptations, coding or resets as part of the initial scope.

### Phase 3 — Local diagnostic agent and ChatGPT integration

Create a local service or command-line agent that exposes a narrow, documented interface to the diagnostic engine.

Preferred design:

- Local-first; no cloud dependency for vehicle communication.
- Explicit allow-list of operations.
- Read-only operations by default.
- Structured JSON output and raw transcript attachments.
- Session IDs and timestamps.
- Clear vehicle and adapter identity.
- No arbitrary shell execution through the agent.
- No arbitrary serial writes exposed to ChatGPT.
- Bind local service to loopback by default.
- Authentication and explicit user consent if any remote access is later added.

Possible integration patterns (evaluate rather than assume):

1. CLI producing structured JSON files that the user can attach to ChatGPT.
2. Local HTTP API on loopback, used by a supported local integration.
3. A separately installed connector/MCP-style bridge, if the user's ChatGPT environment supports it.

Do not assume ChatGPT's hosted code execution can directly access `/dev/ttyUSB0`. A local agent is required for hardware access. Do not expose a listening service to the public internet.

### Phase 4 — User experience and reusable project

Potential deliverables:

- `kdj120-diag` CLI.
- Optional local web dashboard.
- Vehicle profile and adapter profile.
- Session history and comparison.
- Export to JSON, CSV and human-readable Markdown.
- Diagnostic report that can be shared with a mechanic or ChatGPT.
- Hardware abstraction so other ELM327-compatible adapters can be added later.

Keep the first release deliberately small. A reliable connection and trustworthy generic OBD-II reader are more valuable than a broad but unverified feature list.

## 6. Suggested architecture

Use a layered design with clear boundaries:

```text
CLI / Local UI / ChatGPT bridge
              |
       Application services
              |
       Diagnostic engine
       |              |
  OBD-II decoder   Toyota extensions (later)
       |
  Adapter protocol/session
       |
  Transport abstraction
       |
  pySerial / OBDLink SX
       |
  Linux USB serial device
```

Suggested Python package structure (adapt as needed):

```text
kdj120-diag/
  pyproject.toml
  README.md
  docs/
    architecture.md
    safety.md
    adapter-recovery.md
    vehicle-profile.md
  src/kdj120_diag/
    __init__.py
    cli.py
    config.py
    discovery/
      serial_ports.py
      adapter_identity.py
    transport/
      base.py
      serial_transport.py
      transcript.py
    adapters/
      elm327.py
      obdlink_sx.py
    protocols/
      obd_session.py
      protocol_detection.py
    obd2/
      supported_pids.py
      decode.py
      dtc.py
      freeze_frame.py
      readiness.py
    vehicle/
      profile.py
      toyota/
        __init__.py
    services/
      diagnostics.py
      reports.py
    api/
      app.py
      schemas.py
  tests/
    unit/
    integration/
    fixtures/
      serial_transcripts/
```

Do not over-engineer this before Phase 0 works. The initial implementation can be a small CLI plus transport and adapter modules.

## 7. Data model and evidence requirements

Every diagnostic observation should retain:

- UTC timestamp and local display timestamp.
- Session ID.
- Vehicle profile ID and known vehicle metadata.
- Adapter manufacturer/product/serial/USB IDs.
- Port and serial settings.
- Selected OBD protocol and how it was selected.
- ECU/source address or identifier, where available.
- Requested service/mode and PID.
- Raw request and raw response bytes (hex and decoded representation).
- Decoded value, unit and decoder version.
- Support/validity status.
- Errors, timeouts and retry count.

Never discard raw evidence after decoding. Decoders may be corrected later, and raw responses allow re-analysis.

Avoid recording unnecessary personal data or precise location. Do not upload vehicle data automatically.

## 8. Safety and operating rules

Initial policy:

- Read-only by default.
- No arbitrary raw-command console exposed through ChatGPT.
- No clearing DTCs in initial releases.
- No ECU coding, programming, adaptations, actuator tests or service resets.
- No commands that could alter vehicle state without a separate design, explicit user confirmation and a clear explanation.
- Do not run diagnostic tests while driving. Live data capture should be stationary initially; any later road-test workflow must be separately assessed and must not distract the driver.
- Do not probe or bridge OBD connector pins casually.
- Never infer that a missing PID means a fault.
- Never infer that a generic OBD scan covers all vehicle ECUs.

The tool must clearly distinguish:
- Adapter communication failure.
- Vehicle power/ground failure.
- Protocol detection failure.
- ECU no-response.
- Unsupported service/PID.
- Valid negative response.
- Valid decoded result.

## 9. Testing strategy

Build tests before adding broad vehicle features.

### Unit tests

- Serial framing and prompt detection.
- Timeout handling.
- Echo/no-echo handling.
- CR-terminated commands.
- Fragmented responses.
- Invalid/non-ASCII byte handling.
- PID support bitmap parsing.
- PID scaling and units.
- DTC decoding.
- Freeze-frame decoding.

### Transcript fixtures

Store anonymised, reproducible raw transcripts for:

- Adapter startup.
- `ATI` and prompt.
- Protocol identification.
- Supported PID query.
- Valid PID response.
- No-data / unsupported response.
- ECU timeout.
- Malformed response.

### Hardware-in-the-loop tests

- Adapter detected.
- Disconnect/reconnect.
- Adapter reset and prompt recovery.
- Vehicle ignition OFF/ON transitions.
- Protocol detection.
- Generic read-only scan.

Never make CI depend on a physical vehicle or adapter. Use a fake serial transport and transcript fixtures for automated tests.

## 10. Dependencies and implementation preferences

- Python 3, with a modern `pyproject.toml` workflow.
- `pySerial` for serial transport.
- Prefer a small dependency footprint.
- Use type hints and structured logging.
- Use `pytest` for tests.
- Use JSON schemas or typed models for stable API output.
- Avoid a dependency on a GUI for core functionality.
- If using an existing OBD-II Python library, inspect its current API and limitations; do not assume old examples match the installed version.
- Keep transport and protocol logic independently testable.

The previous `python-OBD` attempt encountered an API mismatch: `obd init got an unexpected keyword argument 'port'`. Do not copy that constructor usage. Verify the installed library version and current API before using it. A small controlled transport implementation may be preferable for Phase 0.

## 11. Research requirements

Before claiming compatibility or implementing Toyota-specific features, use primary or credible sources:

- Official OBDLink SX manuals and support documentation.
- Official OBDLink factory-reset instructions and utilities.
- FTDI FT230X documentation.
- Toyota repair manuals / EWD / diagnostic documentation applicable to the exact KDJ120 variant.
- Credible protocol references for ISO 9141, ISO 14230/KWP2000, ISO 15765/CAN and Toyota-specific extensions.

Cite sources in project documentation and record the exact model/year/market scope to which each claim applies.

Do not assume all OBDLink family devices support every protocol or feature. Confirm SX-specific capabilities.

## 12. First coding-agent assignment

Start with **Phase 0 only**.

1. Inspect the host environment and document Python, pySerial, kernel and FTDI driver versions.
2. Implement serial-port discovery and adapter identification.
3. Implement a read-only serial probe with robust capture, timestamps, hex output and bounded timeouts.
4. Add unit tests using a fake serial transport.
5. Add a concise operator guide for the official OBDLink recovery process, clearly separating FTDI EEPROM from OBDLink firmware/configuration.
6. Do not attempt firmware flashing, EEPROM writes, ECU commands or vehicle-specific protocol assumptions.
7. Produce a short report describing what is verified, what remains unknown, and the next safest test.

### Phase 0 acceptance gate

Do not proceed to generic OBD-II scanning until all of the following are true:

- The OBDLink command processor returns a valid, repeatable identification response.
- Prompt handling is reliable.
- The transport captures clean, reproducible raw responses.
- Disconnects and timeouts are handled cleanly.
- The user has reviewed the adapter-recovery findings.

## 13. Handoff notes for the agent

The user prefers patient, incremental troubleshooting and does not want repeated tests that have already been performed. Give one clear next action at a time when interacting with the user.

Do not ask for photos unless essential; the user may have limited upload capacity. The OBD socket has already been located beneath a panel.

Do not treat the current invalid serial bytes as proof of a counterfeit adapter, malicious firmware, or vehicle ECU fault. The current evidence only establishes that the USB bridge enumerates correctly and that serial reads have returned non-ASCII bytes.

The user has not authorised any EEPROM writes, firmware changes, ECU changes or destructive operations.

**Primary success criterion:** a safe, reproducible, Linux-native diagnostic path for the KDJ120, with raw evidence preserved and ChatGPT able to interpret exported results.
