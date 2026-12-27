from unittest import TestCase, mock
from urllib.request import HTTPRedirectHandler

from cliente import consultar, consultar_lote


class ClientTest(TestCase):
    def test_key_stays_on_original_request(self):
        for function, params in ((consultar, "N"), (consultar_lote, ["N"])):
            with mock.patch("cliente.urlopen") as opener, mock.patch("cliente.json.load"):
                function("http://127.0.0.1", params, chave="secret")
                request = opener.call_args.args[0]
                self.assertEqual(request.get_header("X-api-key"), "secret")
                redirect = HTTPRedirectHandler().redirect_request(
                    request, None, 302, "Found", {}, "https://example.com")
                self.assertIsNone(redirect.get_header("X-api-key"))
