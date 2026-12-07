#!/usr/bin/env python3
"""Send NetFlow v5 packets describing heavy traffic to 203.0.113.10, once a second.

Runs inside the end-to-end test container. It exports from 127.0.0.1 and ::1, so
the daemon sees one IPv4 and one IPv6 router.
"""

import socket
import struct
import sys
import time

VICTIM = "203.0.113.10"


def packet(sequence: int) -> bytes:
    header = struct.pack("!HHIIIIBBH", 5, 1, 60_000, int(time.time()), 0, sequence, 0, 0, 0)
    record = struct.pack(
        "!4s4s4sHHIIIIHHBBBBHHBBH",
        socket.inet_aton("198.18.0.1"),
        socket.inet_aton(VICTIM),
        socket.inet_aton("0.0.0.0"),
        1, 2,  # input and output interface
        100_000, 100_000_000,  # packets, bytes
        59_000, 60_000,  # first and last switched
        1234, 53,  # source and destination port
        0, 0, 17, 0,  # padding, TCP flags, protocol (UDP), ToS
        0, 0, 0, 0, 0,  # AS numbers, masks, padding
    )
    return header + record


def main():
    port = int(sys.argv[1])
    targets = [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]
    sockets = [(socket.socket(family, socket.SOCK_DGRAM), host) for family, host in targets]
    sequence = 0
    while True:
        for sock, host in sockets:
            sock.sendto(packet(sequence), (host, port))
        sequence += 1
        time.sleep(1)


if __name__ == "__main__":
    main()
