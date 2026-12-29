'''
netdongle.py: an RfCat dongle reached over the network instead of USB.

The EP5 message stream is carried over UDP, one message per datagram in each
direction, byte for byte what would go over the USB endpoint.  Everything
above the endpoint (radio configuration, RFxmit, RFrecv, peek/poke, ping) is
unchanged.  EP0 control requests have no network form: they are only used for
out-of-band diagnostics of a dongle whose EP5 loop has hung.

    from rflib.netdongle import NetRfCat
    d = NetRfCat(host='192.0.2.10')

or, for any tool written against rflib.RfCat (rfcat, rfcat_server, ...):

    RFCAT_NET=192.0.2.10:1900 rfcat -r
'''
import os
import socket

import rflib
from .chipcon_usb import EP_TIMEOUT_ACTIVE, DEFAULT_USB_TIMEOUT

NET_PORT = 5030


def parse_netaddr(text, port=NET_PORT):
    '''"host", "host:port" or "[v6addr]:port" -> (host, port)'''
    text = text.strip()
    if text.startswith('['):
        host, _, rest = text[1:].partition(']')
        return host, int(rest[1:]) if rest.startswith(':') else port
    if text.count(':') == 1:
        host, _, p = text.partition(':')
        return host, int(p)
    return text, port


class NetRfCat(rflib.RfCat):
    '''
    RfCat over UDP.  host/port default to the RFCAT_NET environment variable,
    so code that only knows RfCat(idx) works when that variable is set.
    '''
    def __init__(self, idx=0, debug=False, copyDongle=None, RfMode=rflib.RFST_SRX, safemode=False, host=None, port=None):
        if host is None:
            host, envport = parse_netaddr(os.environ['RFCAT_NET'])
            port = port or envport
        self._netaddr = (host, port or NET_PORT)
        super().__init__(idx=idx, debug=debug, copyDongle=copyDongle, RfMode=RfMode, safemode=safemode)

    def _internal_select_dongle(self, console=False):
        self.ep5timeout = EP_TIMEOUT_ACTIVE
        family, kind, proto, _, addr = socket.getaddrinfo(self._netaddr[0], self._netaddr[1], type=socket.SOCK_DGRAM)[0]
        sock = socket.socket(family, kind, proto)
        sock.connect(addr)
        self.devnum, self._d, self._do = 0, None, sock

    def _sendEP5(self, buf=None, timeout=DEFAULT_USB_TIMEOUT):
        # the send thread hands over one whole message at a time
        self._do.send(buf)

    def _recvEP5(self, timeout=100):
        self._do.settimeout(max(timeout, 1) / 1000.0)
        try:
            return self._do.recv(65536)
        except (socket.timeout, ConnectionRefusedError):
            return b''

    def _sendEP0(self, request=0, buf=None, value=0x200, index=0, timeout=DEFAULT_USB_TIMEOUT):
        return 0,

    def _recvEP0(self, request=0, length=64, value=0, index=0, timeout=100):
        # two zero bytes read as "no error" to getDebugCodes()
        return b'\0\0'
