import unittest
from fae import i18n


class TranslateTest(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_english_is_untouched(self):
        i18n.set_language("en")
        self.assertEqual(i18n.t("Render picture"), "Render picture")

    def test_spanish(self):
        i18n.set_language("es")
        self.assertEqual(i18n.t("Render picture"), "Renderizar imagen")
        self.assertEqual(i18n.t("     Saluki · idle"), "     Saluki · en espera")
        self.assertEqual(i18n.t("33 of 33 weapons"), "33 de 33 armas")
        self.assertEqual(i18n.t("M4A1"), "M4A1")                    # game names stay
        self.assertEqual(i18n.t("New file: a.cast"), "Archivo nuevo: a.cast")


if __name__ == "__main__":
    unittest.main()
