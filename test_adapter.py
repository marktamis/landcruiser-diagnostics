def main():
    import obd

    connection = obd.OBD(
        "/dev/ttyUSB0",
        baudrate=115200,
        fast=False,
        timeout=5
    )

    print("Adapter connected:", connection.status())
    print("Car connected:", connection.is_connected())
    print("Port:", connection.port_name())
    print("Protocol:", connection.protocol_name())

    connection.close()


if __name__ == "__main__":
    main()
