def main():
    import serial
    import time

    connection = serial.Serial(
        '/dev/ttyUSB0',
        timeout=0.2,
        write_timeout=2,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False
    )

    for baud in [9600, 19200, 38400, 57600, 115200, 230400]:
        connection.baudrate = baud
        time.sleep(0.3)
        connection.reset_input_buffer()

        connection.write(b'ATI\r')
        connection.flush()

        data = bytearray()
        deadline = time.monotonic() + 1.5

        while time.monotonic() < deadline:
            chunk = connection.read(128)
            if chunk:
                data.extend(chunk)

        print(f'{baud:6}: {data!r} | {data.hex(" ")}')

    connection.close()


if __name__ == "__main__":
    main()
