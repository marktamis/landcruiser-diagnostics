"""Read-only OBDLink SX discovery and adapter identity probe."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
import json
import sys
import time
from typing import Callable, Protocol

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # discovery can report a useful error when pySerial is absent
    serial = None
    list_ports = None


SX_VID = 0x0403
SX_PID = 0x6015


class PortLike(Protocol):
    port: str
    baudrate: int
    timeout: float | None
    write_timeout: float | None
    bytesize: int
    parity: str
    stopbits: float
    xonxoff: bool
    rtscts: bool
    dsrdtr: bool
    is_open: bool

    def read(self, size: int = 1) -> bytes: ...
    def write(self, data: bytes) -> int: ...
    def flush(self) -> None: ...
    def close(self) -> None: ...


@dataclass(frozen=True)
class PortInfo:
    device: str
    description: str
    manufacturer: str | None
    product: str | None
    serial_number: str | None
    vid: int | None
    pid: int | None
    hwid: str
    likely_obdlink_sx: bool


@dataclass(frozen=True)
class ProbeResult:
    status: str
    wake_status: str
    identity_status: str
    response_hex: str
    response_ascii: str
    prompt_seen: bool
    started_utc: str
    elapsed_seconds: float


def discover_ports() -> list[PortInfo]:
    """List serial ports and flag the known OBDLink SX USB identity."""
    if list_ports is None:
        raise RuntimeError("pySerial is required; activate .venv or install pyserial")

    result = []
    for port in sorted(list_ports.comports(), key=lambda item: item.device):
        result.append(
            PortInfo(
                device=port.device,
                description=port.description or "",
                manufacturer=port.manufacturer,
                product=port.product,
                serial_number=port.serial_number,
                vid=port.vid,
                pid=port.pid,
                hwid=port.hwid or "",
                likely_obdlink_sx=port.vid == SX_VID and port.pid == SX_PID,
            )
        )
    return result


def watch_ports(
    *,
    interval_seconds: float = 1.0,
    output: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
    enumerate_ports: Callable[[], list[PortInfo]] = discover_ports,
) -> None:
    """Report serial-device attach and detach events until interrupted."""
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    previous: dict[str, PortInfo] = {}
    while True:
        current_list = enumerate_ports()
        current = {port.device: port for port in current_list}
        for device in sorted(current.keys() - previous.keys()):
            output(json.dumps({"event": "connected", **asdict(current[device])}))
        for device in sorted(previous.keys() - current.keys()):
            output(json.dumps({"event": "disconnected", **asdict(previous[device])}))
        previous = current
        sleep(interval_seconds)


def classify_response(response: bytes) -> str:
    """Classify an adapter reply without interpreting non-ASCII bytes."""
    if not response:
        return "empty_response"
    prompt_seen = b">" in response
    try:
        decoded = response.decode("ascii")
    except UnicodeDecodeError:
        return "non_ascii_response"
    if prompt_seen:
        return "ascii_with_prompt"
    return "ascii_without_prompt" if decoded.strip() else "empty_response"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _record(event: str, data: bytes, started: float, output: Callable[[str], None]) -> None:
    output(
        json.dumps(
            {
                "timestamp_utc": _utc_now(),
                "monotonic_seconds": round(time.monotonic() - started, 6),
                "direction": event,
                "hex": data.hex(" "),
                "ascii": data.decode("ascii", errors="backslashreplace"),
            },
            ensure_ascii=True,
        )
    )


def read_until_prompt(
    port: PortLike,
    timeout_seconds: float,
    started: float,
    output: Callable[[str], None],
) -> bytes:
    """Read fragmented bytes until a prompt or a bounded deadline."""
    deadline = time.monotonic() + timeout_seconds
    response = bytearray()
    while time.monotonic() < deadline:
        chunk = port.read(256)
        if chunk:
            response.extend(chunk)
            _record("rx", chunk, started, output)
            if b">" in chunk:
                break
    return bytes(response)


def run_probe(
    port: PortLike,
    *,
    timeout_seconds: float = 2.0,
    output: Callable[[str], None] = print,
) -> ProbeResult:
    """Send only CR followed by ATI, capturing both bounded responses."""
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")

    started_utc = _utc_now()
    started = time.monotonic()
    responses: list[bytes] = []
    try:
        for command in (b"\r", b"ATI\r"):
            _record("tx", command, started, output)
            port.write(command)
            port.flush()
            responses.append(read_until_prompt(port, timeout_seconds, started, output))
    finally:
        port.close()

    response = responses[-1]
    status = classify_response(response)
    try:
        response_ascii = response.decode("ascii")
    except UnicodeDecodeError:
        response_ascii = response.decode("ascii", errors="backslashreplace")
    prompt_seen = b">" in response
    return ProbeResult(
        status=status,
        wake_status=classify_response(responses[0]),
        identity_status=status,
        response_hex=response.hex(" "),
        response_ascii=response_ascii,
        prompt_seen=prompt_seen,
        started_utc=started_utc,
        elapsed_seconds=round(time.monotonic() - started, 6),
    )


def _serial_factory(port: str, timeout_seconds: float) -> PortLike:
    if serial is None:
        raise RuntimeError("pySerial is required; activate .venv or install pyserial")

    # pySerial 3.5's POSIX open() asserts its default DTR/RTS states. Suppress
    # those implicit line operations; the bring-up probe must not pulse them.
    class NoImplicitLineControlSerial(serial.Serial):
        def _update_dtr_state(self) -> None:
            return

        def _update_rts_state(self) -> None:
            return

    instance = NoImplicitLineControlSerial(
        port=None,
        baudrate=115200,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=min(timeout_seconds, 0.1),
        write_timeout=timeout_seconds,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
        exclusive=True,
    )
    instance.port = port
    instance.open()
    return instance


def _print_ports() -> int:
    try:
        ports = discover_ports()
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 2
    if not ports:
        print("No serial ports found.")
        return 1
    for port in ports:
        print(json.dumps(asdict(port), ensure_ascii=True))
    return 0


def _probe(port_name: str, timeout_seconds: float) -> int:
    started_utc = _utc_now()
    try:
        port = _serial_factory(port_name, timeout_seconds)
        print(
            json.dumps(
                {
                    "event": "serial_open",
                    "timestamp_utc": started_utc,
                    "port": port_name,
                    "baudrate": 115200,
                    "bytesize": 8,
                    "parity": "N",
                    "stopbits": 1,
                    "xonxoff": False,
                    "rtscts": False,
                    "dsrdtr": False,
                    "dtr_rts": "implicit line changes suppressed",
                    "pyserial_version": _pyserial_version(),
                }
            )
        )
        result = run_probe(port, timeout_seconds=timeout_seconds)
    except (OSError, RuntimeError, ValueError) as error:
        print(
            json.dumps(
                {
                    "event": "error",
                    "category": "serial_io_error",
                    "timestamp_utc": _utc_now(),
                    "error": str(error),
                }
            )
        )
        return 2
    print(json.dumps({"event": "result", **asdict(result)}, ensure_ascii=True))
    return 0 if result.status == "ascii_with_prompt" else 1


def _pyserial_version() -> str:
    try:
        return version("pyserial")
    except PackageNotFoundError:
        return "unknown"


def _watch(interval_seconds: float) -> int:
    try:
        watch_ports(interval_seconds=interval_seconds)
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, ValueError) as error:
        print(json.dumps({"event": "error", "timestamp_utc": _utc_now(), "error": str(error)}))
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ports", help="list serial devices and identify likely SX adapters")
    watch_parser = commands.add_parser("watch", help="report serial device connect/disconnect events")
    watch_parser.add_argument("--interval", type=float, default=1.0, help="poll interval in seconds")
    probe_parser = commands.add_parser("probe", help="send only CR and ATI to one serial device")
    probe_parser.add_argument("port", help="serial port path selected from the ports listing")
    probe_parser.add_argument("--timeout", type=float, default=2.0, help="seconds per command (default: 2)")
    args = parser.parse_args(argv)
    if args.command == "ports":
        return _print_ports()
    if args.command == "watch":
        return _watch(args.interval)
    return _probe(args.port, args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
