# -*- coding: utf-8 -*-
"""Pruebas de ForgetDeviceUseCase (application/use_cases/forget_device.py).

Verifica la re-enumeracion exitosa, la re-enumeracion fallida, el caso
location_id=None y que el caso de uso nunca lanza.

Sin hardware, sin sockets, sin dependencias externas.
"""
import unittest

from pulseboot.application.results import OperationResult
from tests.application.fakes.fake_usb_enumerator import FakeUsbEnumerator

from pulseboot.application.use_cases.forget_device import ForgetDeviceUseCase


class TestForgetDeviceReenumerate(unittest.TestCase):
    """ForgetDeviceUseCase intenta re-enumerar el dispositivo y reporta el resultado."""

    def test_reenumerate_exitoso_devuelve_success_true(self):
        """location_id valido, reenumerate=True -> result.success es True."""
        enumerator = FakeUsbEnumerator(reenumerate_result=True)
        uc = ForgetDeviceUseCase(usb_enumerator=enumerator)

        result = uc.execute(location_id=1000)

        self.assertIsInstance(result, OperationResult)
        self.assertTrue(result.success)
        self.assertIsInstance(result.message_key, str)
        # Se llamo a reenumerate con el location_id correcto.
        self.assertIn(1000, enumerator.reenumerate_calls)

    def test_reenumerate_exitoso_clave_es_forget_ok(self):
        """location_id valido, reenumerate=True -> clave 'forget.ok'."""
        uc = ForgetDeviceUseCase(usb_enumerator=FakeUsbEnumerator(reenumerate_result=True))

        result = uc.execute(location_id=1000)

        self.assertEqual(result.message_key, "forget.ok")

    def test_reenumerate_fallido_devuelve_success_false(self):
        """location_id valido, reenumerate=False -> result.success es False."""
        enumerator = FakeUsbEnumerator(reenumerate_result=False)
        uc = ForgetDeviceUseCase(usb_enumerator=enumerator)

        result = uc.execute(location_id=1000)

        self.assertFalse(result.success)
        self.assertIsInstance(result.message_key, str)
        self.assertGreater(len(result.message_key), 0)

    def test_reenumerate_fallido_clave_es_forget_fail(self):
        """location_id valido, reenumerate=False -> clave 'forget.fail'."""
        uc = ForgetDeviceUseCase(usb_enumerator=FakeUsbEnumerator(reenumerate_result=False))

        result = uc.execute(location_id=1000)

        self.assertEqual(result.message_key, "forget.fail")

    def test_location_id_none_devuelve_false_sin_llamar_reenumerate(self):
        """location_id=None -> result.success=False sin intentar reenumerate."""
        enumerator = FakeUsbEnumerator(reenumerate_result=True)
        uc = ForgetDeviceUseCase(usb_enumerator=enumerator)

        result = uc.execute(location_id=None)

        self.assertFalse(result.success)
        # No se debe llamar a reenumerate cuando no hay location_id.
        self.assertEqual(len(enumerator.reenumerate_calls), 0)

    def test_location_id_none_clave_es_forget_no_location(self):
        """location_id=None -> clave 'forget.no_location'."""
        uc = ForgetDeviceUseCase(usb_enumerator=FakeUsbEnumerator(reenumerate_result=True))

        result = uc.execute(location_id=None)

        self.assertEqual(result.message_key, "forget.no_location")

    def test_nunca_lanza_con_location_id_valido(self):
        """execute() nunca lanza excepcion con cualquier location_id valido."""
        enumerator = FakeUsbEnumerator(reenumerate_result=False)
        uc = ForgetDeviceUseCase(usb_enumerator=enumerator)

        try:
            uc.execute(location_id=0)
            uc.execute(location_id=336592896)
            uc.execute(location_id=None)
        except Exception as exc:
            self.fail(
                "ForgetDeviceUseCase lanzo inesperadamente: {}".format(exc)
            )

    def test_message_key_resultado_es_cadena_no_vacia(self):
        """La clave del resultado es siempre una cadena no vacia."""
        for result_val in (True, False):
            with self.subTest(reenumerate_result=result_val):
                uc = ForgetDeviceUseCase(
                    usb_enumerator=FakeUsbEnumerator(reenumerate_result=result_val)
                )
                result = uc.execute(location_id=1000)
                self.assertIsInstance(result.message_key, str)
                self.assertGreater(len(result.message_key), 0)


if __name__ == "__main__":
    unittest.main()
