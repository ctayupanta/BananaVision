"""Regresión: PIN, eliminación de referencias y exclusión de dos contadores."""
from __future__ import annotations
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from acceso_admin import AccesoAdmin, validar_pin
from contador_exclusivo import ContadorExclusivo
from registro import RegistroMarcas
from vision import BrandRecognizer
from eventos import EventStore, payload_evento

ROOT=Path(__file__).resolve().parents[1]


class PinAndKioskTests(unittest.TestCase):
    def test_pin_is_salted_hashed_persistent_and_can_change(self):
        with tempfile.TemporaryDirectory() as directory:
            access=AccesoAdmin(Path(directory))
            self.assertFalse(access.configurado)
            with self.assertRaises(ValueError):
                validar_pin('123456')
            with self.assertRaises(ValueError):
                validar_pin('1234')
            access.establecer('608243')
            self.assertTrue(access.configurado)
            data=(Path(directory)/'pin_admin.json').read_text()
            self.assertNotIn('608243',data)
            self.assertEqual((Path(directory)/'pin_admin.json').stat().st_mode & 0o777, 0o600)
            self.assertTrue(AccesoAdmin(Path(directory)).verificar('608243'))
            with self.assertRaises(PermissionError):
                access.establecer('801492')
            access.establecer('801492',reemplazar=True)
            self.assertFalse(access.verificar('608243'))
            self.assertTrue(access.verificar('801492'))

    def test_pin_lockout_after_five_wrong_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            access=AccesoAdmin(Path(directory))
            access.establecer('608243')
            for _ in range(5):
                self.assertFalse(access.verificar('111222'))
            self.assertGreater(access.segundos_bloqueo(),0)
            self.assertFalse(access.verificar('608243'))

    def test_deleted_logo_photo_only_removes_one_reference(self):
        import cv2
        img=cv2.imread(str(ROOT/'demo/logo_solfruta.jpg'))
        self.assertIsNotNone(img)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            registry=RegistroMarcas(root,BrandRecognizer())
            registry.add_frame('Solfruta','solfruta',img)
            registry.add_frame('Solfruta','solfruta',img)
            store=EventStore(root/'eventos.sqlite3')
            store.insert('solfruta','local')
            before=registry.list()[0]['fotos']
            self.assertTrue(registry.delete_photo('solfruta',before[0]['id']))
            self.assertFalse((root/'referencias'/f"{before[0]['id']}.jpg").exists())
            self.assertEqual(len(registry.list()[0]['fotos']),1)
            self.assertEqual(store.summary()['hoy'],1)
            self.assertEqual(payload_evento({'fecha':'2026-11-15','logo_id':'solfruta',
                                             'cantidad_cajas':1}),
                             {'fecha':'2026-11-15','logo_id':'solfruta','cantidad_cajas':1})
            self.assertTrue(registry.delete_photo('solfruta',before[1]['id']))
            self.assertEqual(registry.list()[0]['logo_id'],'solfruta')
            self.assertEqual(registry.list()[0]['fotos'],[])
            store.close()

    def test_only_one_counter_for_same_data_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with ContadorExclusivo(directory):
                with self.assertRaisesRegex(RuntimeError,'Ya hay otro contador'):
                    with ContadorExclusivo(directory):
                        pass
            with ContadorExclusivo(directory):
                pass


if __name__=='__main__':
    unittest.main()
