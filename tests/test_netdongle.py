import os
import socket
import threading
import unittest


class Responder(threading.Thread):
    '''a UDP peer that answers every EP5 message with itself ("@" + message), as a ping is answered'''
    def __init__(self):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('127.0.0.1', 0))
        self.port = self.sock.getsockname()[1]
        self.seen = []

    def run(self):
        while True:
            msg, peer = self.sock.recvfrom(65536)
            self.seen.append(msg)
            self.sock.sendto(b'@' + msg, peer)


class NetDongleTests(unittest.TestCase):

    def test_parse_netaddr(self):
        from rflib.netdongle import parse_netaddr, NET_PORT
        self.assertEqual(parse_netaddr('host'), ('host', NET_PORT))
        self.assertEqual(parse_netaddr('host:1234'), ('host', 1234))
        self.assertEqual(parse_netaddr('[fd00::1]:1234'), ('fd00::1', 1234))
        self.assertEqual(parse_netaddr('[fd00::1]'), ('fd00::1', NET_PORT))
        self.assertEqual(parse_netaddr('fd00::1'), ('fd00::1', NET_PORT))

    def test_one_message_per_datagram(self):
        from rflib.netdongle import NetRfCat
        from rflib.const import APP_SYSTEM, SYS_CMD_PING
        peer = Responder()
        peer.start()
        d = NetRfCat(host='127.0.0.1', port=peer.port, safemode=True)
        payload = bytes(range(200))                 # longer than one 64-byte USB packet
        reply, _ = d.send(APP_SYSTEM, SYS_CMD_PING, payload, 1000)
        self.assertEqual(reply, payload)
        self.assertEqual(len(peer.seen), 1)
        self.assertEqual(peer.seen[0], bytes([APP_SYSTEM, SYS_CMD_PING, 200, 0]) + payload)
        self.assertEqual(d.getDebugCodes(), (0, 0))

    def test_rfxmit_returns_the_dongles_answer(self):
        from rflib.netdongle import NetRfCat
        from rflib.const import APP_NIC, NIC_XMIT

        class Busy(Responder):
            def run(self):
                while True:
                    msg, peer = self.sock.recvfrom(65536)
                    self.sock.sendto(b'@' + bytes([APP_NIC, NIC_XMIT, 1, 0, 0xfe]), peer)

        peer = Busy()
        peer.start()
        d = NetRfCat(host='127.0.0.1', port=peer.port, safemode=True)
        self.assertEqual(d.RFxmit(b'HALLO'), 0xfe)       # RC_TEMP_ERR_BUFFER_NOT_AVAILABLE: retry

    def test_environment_switch(self):
        import subprocess, sys
        out = subprocess.check_output([sys.executable, '-c', 'import rflib; print(rflib.RfCat.__name__)'],
                                      env=dict(os.environ, RFCAT_NET='127.0.0.1:1'))
        self.assertEqual(out.strip(), b'NetRfCat')
