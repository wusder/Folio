import socket
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import server


class LanAddressTests(unittest.TestCase):
    def setUp(self):
        self.adapters = {
            "vEthernet (WSL)": [SimpleNamespace(family=socket.AF_INET, address="172.20.64.1", netmask="255.255.240.0")],
            "Wi-Fi": [SimpleNamespace(family=socket.AF_INET, address="192.168.0.77", netmask="255.255.255.0")],
        }
        self.stats = {
            "vEthernet (WSL)": SimpleNamespace(isup=True),
            "Wi-Fi": SimpleNamespace(isup=True),
        }

    def test_prefers_physical_wifi_over_virtual_default_route(self):
        with patch("psutil.net_if_addrs", return_value=self.adapters), \
             patch("psutil.net_if_stats", return_value=self.stats), \
             patch.object(server, "_route_ipv4", return_value="172.20.64.1"):
            self.assertEqual(server.lan_ip(), "192.168.0.77")
            self.assertEqual(server.lan_addresses()[0]["interface"], "Wi-Fi")

    def test_never_advertises_172_even_when_it_is_the_default_route(self):
        with patch("psutil.net_if_addrs", return_value=self.adapters), \
             patch("psutil.net_if_stats", return_value=self.stats), \
             patch.object(server, "_route_ipv4", return_value="172.20.64.1"):
            addresses = server.lan_addresses()
            self.assertTrue(addresses)
            self.assertTrue(all(x["ip"].startswith("192.168.") for x in addresses))
            self.assertNotIn("172.20.64.1", [x["ip"] for x in addresses])
            self.assertEqual(server.lan_ip(), "192.168.0.77")

    def test_no_192168_adapter_means_no_advertised_ip(self):
        only_virtual = {"vEthernet (WSL)": self.adapters["vEthernet (WSL)"]}
        with patch("psutil.net_if_addrs", return_value=only_virtual), \
             patch("psutil.net_if_stats", return_value={"vEthernet (WSL)": self.stats["vEthernet (WSL)"]}), \
             patch.object(server, "_route_ipv4", return_value="172.20.64.1"), \
             patch.object(server, "_powershell_wifi_addresses", return_value=[]):
            self.assertEqual(server.lan_addresses(), [])
            self.assertIsNone(server.lan_ip())

    def test_172_peer_is_never_accepted_as_phone_lan_peer(self):
        with patch("psutil.net_if_addrs", return_value=self.adapters), \
             patch("psutil.net_if_stats", return_value=self.stats):
            self.assertFalse(server.lan_peer_is_local("172.20.64.2"))

    def test_phone_in_same_wifi_subnet_can_open_plain_ip_url(self):
        with patch("psutil.net_if_addrs", return_value=self.adapters), \
             patch("psutil.net_if_stats", return_value=self.stats):
            self.assertTrue(server.lan_peer_is_local("192.168.0.35"))
            self.assertFalse(server.lan_peer_is_local("192.168.1.35"))
            self.assertFalse(server.lan_peer_is_local("203.0.113.12"))


    def test_handler_accepts_plain_ip_from_same_lan_without_token(self):
        old = dict(server.APP_CONTROL)
        try:
            server.APP_CONTROL.update(lan_enabled=True)
            handler = object.__new__(server.Handler)
            handler.client_address = ("192.168.0.35", 54321)
            handler.command = "GET"
            handler.headers = {}
            handler.reply = lambda *args, **kwargs: self.fail("same-subnet phone should not need a token")
            with patch.object(server, "lan_peer_is_local", return_value=True):
                self.assertTrue(handler.authorize_lan())
        finally:
            server.APP_CONTROL.clear()
            server.APP_CONTROL.update(old)

    def test_handler_rejects_non_lan_peer_without_token(self):
        old = dict(server.APP_CONTROL)
        try:
            server.APP_CONTROL.update(lan_enabled=True)
            handler = object.__new__(server.Handler)
            handler.client_address = ("203.0.113.12", 54321)
            handler.command = "GET"
            handler.path = "/"
            handler.headers = {}
            replies = []
            handler.reply = lambda *args, **kwargs: replies.append(args)
            with patch.object(server, "lan_peer_is_local", return_value=False):
                self.assertFalse(handler.authorize_lan())
            self.assertTrue(replies)
            self.assertEqual(replies[0][0], 403)
        finally:
            server.APP_CONTROL.clear()
            server.APP_CONTROL.update(old)

    def test_status_uses_plain_ipv4_url_without_query_token(self):
        old = dict(server.APP_CONTROL)
        try:
            server.APP_CONTROL.update(lan_enabled=True, lan_port=30413, internal_port=38173)
            with patch.object(server, "lan_ip", return_value="192.168.0.77"), \
                 patch.object(server, "lan_addresses", return_value=[{"ip": "192.168.0.77", "interface": "Wi-Fi"}]):
                result = server.app_status()
            self.assertEqual(result["lan_url"], "http://192.168.0.77:30413/")
            self.assertNotIn("folio_key", result["lan_url"])
        finally:
            server.APP_CONTROL.clear()
            server.APP_CONTROL.update(old)

    def test_release_uses_a_port_range_separate_from_legacy_versions(self):
        self.assertEqual(server.LAN_PORTS, tuple(range(30413, 30419)))
        self.assertTrue(all(port not in range(3000, 3011) for port in server.LAN_PORTS))

    def test_status_announces_current_server_version(self):
        old = dict(server.APP_CONTROL)
        try:
            server.APP_CONTROL.update(lan_enabled=True, lan_port=30413, internal_port=38173)
            with patch.object(server, "lan_ip", return_value="192.168.0.77"), \
                 patch.object(server, "lan_addresses", return_value=[{"ip": "192.168.0.77", "interface": "Wi-Fi"}]):
                result = server.app_status()
            self.assertEqual(result["app_version"], "1.4.7")
            self.assertEqual(result["lan_url"], "http://192.168.0.77:30413/")
        finally:
            server.APP_CONTROL.clear()
            server.APP_CONTROL.update(old)


if __name__ == "__main__":
    unittest.main()
