"""The fixed, fictitious images of the docs battery (METHODOLOGY.md 1): valid PNGs of a size the vision presets read,
made by a generator that holds no valid CPF or CNPJ and names no real brand."""
import json
import re
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "cases" / "docs"
GENERATOR = ROOT / "scripts" / "make_docs_images.py"
DOCS_CASES = ROOT / "cases" / "docs.jsonl"
BRANDS = ("Fleury", "Dasa", "Hermes Pardini", "Tanita", "InBody", "Omron", "Drogasil", "Raia", "Pague Menos",
          "Carrefour")


def png_size(path):
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def _digits(s):
    return [int(ch) for ch in s if ch.isdigit()]


def cpf_is_valid(cpf):
    d = _digits(cpf)
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        check = sum(d[i] * (n + 1 - i) for i in range(n)) * 10 % 11 % 10
        if check != d[n]:
            return False
    return True


def cnpj_is_valid(cnpj):
    d = _digits(cnpj)
    if len(d) != 14 or len(set(d)) == 1:
        return False
    for n, weights in ((12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]), (13, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])):
        r = sum(a * b for a, b in zip(d[:n], weights)) % 11
        if (0 if r < 2 else 11 - r) != d[n]:
            return False
    return True


class TestDocsImages(unittest.TestCase):
    def test_check_digit_helpers(self):
        self.assertTrue(cpf_is_valid("529.982.247-25"))
        self.assertFalse(cpf_is_valid("529.982.247-24"))
        self.assertTrue(cnpj_is_valid("11.222.333/0001-81"))
        self.assertFalse(cnpj_is_valid("11.222.333/0001-80"))

    def test_every_png_is_a_valid_png_of_sane_size(self):
        pngs = sorted(IMAGES.glob("*.png"))
        self.assertGreaterEqual(len(pngs), 5)
        for p in pngs:
            with self.subTest(image=p.name):
                size = png_size(p)
                self.assertIsNotNone(size, "not a PNG")
                self.assertTrue(all(600 <= side <= 2000 for side in size), size)

    def test_the_generator_has_no_valid_cpf_or_cnpj(self):
        body = GENERATOR.read_text(encoding="utf-8")
        for cpf in re.findall(r"\d{3}\.\d{3}\.\d{3}-\d{2}", body):
            self.assertFalse(cpf_is_valid(cpf), cpf)
        for cnpj in re.findall(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", body):
            self.assertFalse(cnpj_is_valid(cnpj), cnpj)

    def test_every_png_is_used_by_a_case(self):
        used = {json.loads(l)["image"].split("/", 1)[1] for l in DOCS_CASES.read_text(encoding="utf-8").splitlines()
                if l.strip()}
        self.assertEqual(sorted(p.name for p in IMAGES.glob("*.png") if p.name not in used), [])

    def test_the_thermal_receipt_cases_add_up(self):
        cases = {c["id"]: c for c in map(json.loads, DOCS_CASES.read_text(encoding="utf-8").splitlines())}
        s = cases["receipt3_summary"]["expected"]
        self.assertAlmostEqual(s["subtotal"] - s["descontos"], s["total"], places=6)
        cash = cases["receipt3_cash"]["expected"]
        self.assertAlmostEqual(s["pago_no_pix"] + cash["pago_em_dinheiro"] - s["total"], cash["troco"], places=6)

    def test_the_generator_names_no_real_brand(self):
        body = GENERATOR.read_text(encoding="utf-8").lower()
        self.assertEqual([b for b in BRANDS if b.lower() in body], [])


if __name__ == "__main__":
    unittest.main()
