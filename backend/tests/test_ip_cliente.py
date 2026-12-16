"""IP real del visitante detrás de proxies (Caddy en Docker, Coolify): solo se cree X-Forwarded-For de un proxy conocido."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.main import _ip_cliente


def pedido(directa: str, reenviada: str = ""):
    return SimpleNamespace(client=SimpleNamespace(host=directa), headers={"x-forwarded-for": reenviada} if reenviada else {})


class IpClienteTest(unittest.TestCase):
    def test_proxy_exacto_como_antes(self):
        with patch.dict(os.environ, {"AVISMART_PROXIES_CONFIABLES": "172.31.250.10"}):
            self.assertEqual(_ip_cliente(pedido("172.31.250.10", "190.42.10.7")), "190.42.10.7")
            self.assertEqual(_ip_cliente(pedido("172.31.250.11", "190.42.10.7")), "172.31.250.11")

    def test_rango_de_la_red_interna(self):
        with patch.dict(os.environ, {"AVISMART_PROXIES_CONFIABLES": "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"}):
            self.assertEqual(_ip_cliente(pedido("10.0.3.5", "190.42.10.7")), "190.42.10.7")
            self.assertEqual(_ip_cliente(pedido("172.18.0.4", "190.42.10.7, 172.18.0.2")), "190.42.10.7")

    def test_desde_internet_no_se_cree_el_encabezado(self):
        with patch.dict(os.environ, {"AVISMART_PROXIES_CONFIABLES": "172.16.0.0/12"}):
            self.assertEqual(_ip_cliente(pedido("190.42.10.7", "1.2.3.4")), "190.42.10.7")

    def test_valores_raros_no_rompen(self):
        with patch.dict(os.environ, {"AVISMART_PROXIES_CONFIABLES": "no-es-rango/99, ,testclient"}):
            self.assertEqual(_ip_cliente(pedido("testclient", "9.9.9.9")), "9.9.9.9")
            self.assertEqual(_ip_cliente(pedido("10.0.0.1", "9.9.9.9")), "10.0.0.1")


if __name__ == "__main__":
    unittest.main()
