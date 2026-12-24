import errno
import unittest
from unittest.mock import Mock, call
from run import bind_local, HOST


class Launcher(unittest.TestCase):
    def test_windows_reserved(self):
        sock = Mock()
        sock.bind.side_effect = [PermissionError(errno.EACCES, "reserved"), None]
        sock.getsockname.return_value = (HOST, 19101)
        self.assertEqual(bind_local(sock), 19101)
        self.assertEqual(sock.bind.call_args_list, [call((HOST, 8765)), call((HOST, 0))])

    def test_busy(self):
        sock = Mock()
        sock.bind.side_effect = OSError(errno.EADDRINUSE, "busy")
        with self.assertRaises(SystemExit):
            bind_local(sock)
        self.assertEqual(sock.bind.call_count, 1)
