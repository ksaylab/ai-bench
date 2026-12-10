"""Draws the fixed images of the docs battery (cases/docs/*.png) from the made-up data in DOCS.

Run once; the PNGs it writes are committed and are what the battery uses (their bytes are in the battery hash), so
running it again with another Pillow or font does not change the battery. Needs Pillow (not a dependency of aibench):

    python3 scripts/make_docs_images.py            # writes cases/docs/

Everything here is fictitious and looks it: invented names, CPF and CNPJ with invalid check digits, generic
laboratory, device, clinic and shop names. The document text is Brazilian Portuguese, like the chat_pt battery.
Fonts: Open Sauce Sans, Courier Prime and Caveat (SIL Open Font License, scripts/docs_fonts/).
"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = Path(__file__).resolve().parent / "docs_fonts"
SANS = FONTS / "open-sauce" / "OpenSauceSans-Regular.ttf"
SANS_BOLD = FONTS / "open-sauce" / "OpenSauceSans-Bold.ttf"
MONO = FONTS / "courier-prime" / "CourierPrime-Regular.ttf"
MONO_BOLD = FONTS / "courier-prime" / "CourierPrime-Bold.ttf"
HAND = FONTS / "caveat" / "Caveat.ttf"
INK, GREY, PAPER = (25, 25, 30), (95, 95, 100), (252, 251, 247)
PATIENT = "Paciente Exemplo da Silva"
CPF = "123.456.789-00"  # invalid check digits on purpose
SEED = 2026

# The values the cases ask for (cases/docs.jsonl takes its `expected` from here).
DOCS = {
    "body-composition-1": {
        "date": "14/03/2026", "age": 41, "height_cm": 172, "weight_kg": 78.4, "bmi": 26.5, "fat_pct": 24.6,
        "muscle_kg": 33.1, "water_l": 43.2, "visceral": 9, "bmr_kcal": 1684,
    },
    "blood-panel-1": {
        "date": "02/04/2026",
        "rows": [  # (section, analyte, result, unit, reference)
            ("HEMOGRAMA", "Hemácias", "4,62", "milhões/mm³", "4,30 a 5,70"),
            ("HEMOGRAMA", "Hemoglobina", "13,9", "g/dL", "13,0 a 17,0"),
            ("HEMOGRAMA", "Hematócrito", "41,8", "%", "39,0 a 50,0"),
            ("HEMOGRAMA", "Leucócitos", "7.840", "/mm³", "3.500 a 10.500"),
            ("HEMOGRAMA", "Plaquetas", "248.000", "/mm³", "150.000 a 450.000"),
            ("BIOQUÍMICA", "Glicose", "104", "mg/dL", "70 a 99"),
            ("BIOQUÍMICA", "Colesterol total", "212", "mg/dL", "inferior a 190"),
            ("BIOQUÍMICA", "HDL", "48", "mg/dL", "superior a 40"),
            ("BIOQUÍMICA", "LDL", "138", "mg/dL", "inferior a 130"),
            ("BIOQUÍMICA", "Triglicerídeos", "131", "mg/dL", "inferior a 150"),
            ("BIOQUÍMICA", "Creatinina", "0,94", "mg/dL", "0,70 a 1,30"),
            ("BIOQUÍMICA", "TSH", "2,31", "µUI/mL", "0,45 a 4,50"),
            ("BIOQUÍMICA", "Vitamina D", "27,4", "ng/mL", "30 a 100"),
        ],
        "out_of_range": ["Glicose", "Colesterol total", "LDL", "Vitamina D"],
    },
    "prescription-1": {
        "date": "20/05/2026",
        "items": [
            ("Amoxicilina 500 mg", "21 cápsulas", "Tomar 1 cápsula de 8 em 8 horas, por 7 dias."),
            ("Ibuprofeno 400 mg", "10 comprimidos", "Tomar 1 comprimido de 12 em 12 horas, se houver dor, por até 5 dias."),
        ],
    },
    "prescription-2-handwritten": {
        "date": "03/06/2026",
        "items": [
            ("Losartana 50 mg", "Tomar 1 comprimido pela manhã. Uso contínuo."),
            ("Omeprazol 20 mg", "Tomar 1 cápsula em jejum, por 30 dias."),
        ],
    },
    "meal-plan-1": {
        "kcal": "1.800", "water_l": "2,5",
        "meals": [
            ("Café da manhã", "07:00", ["2 fatias de pão integral (50 g)", "1 ovo mexido", "1 banana (100 g)",
                                        "Café sem açúcar"]),
            ("Lanche da manhã", "10:00", ["1 iogurte natural (170 g)", "1 colher de sopa de aveia (15 g)"]),
            ("Almoço", "12:30", ["4 colheres de sopa de arroz integral (100 g)", "1 concha de feijão (80 g)",
                                 "Frango grelhado (120 g)", "Salada verde à vontade", "1 colher de chá de azeite"]),
            ("Lanche da tarde", "16:00", ["1 maçã (130 g)", "10 castanhas de caju (15 g)"]),
            ("Jantar", "19:30", ["Peixe assado (150 g)", "Legumes cozidos (200 g)", "2 batatas pequenas (120 g)"]),
            ("Ceia", "22:00", ["1 xícara de chá sem açúcar"]),
        ],
    },
    "receipt-1": {
        "shop": "MERCADO EXEMPLO LTDA", "cnpj": "12.345.678/0001-00", "date": "11/07/2026 18:42",
        "items": [  # (description, quantity, unit, unit price, line total)
            ("ARROZ TIPO 1 5KG", "1", "UN", "27,90", "27,90"),
            ("FEIJAO CARIOCA 1KG", "2", "UN", "8,49", "16,98"),
            ("LEITE INTEGRAL 1L", "12", "UN", "4,79", "57,48"),
            ("CAFE TORRADO 500G", "1", "UN", "18,90", "18,90"),
            ("BANANA PRATA KG", "1,235", "KG", "6,99", "8,63"),
            ("AZEITE EXTRA VIRGEM 500ML", "1", "UN", "39,90", "39,90"),
        ],
        "subtotal": "169,79", "discount": "10,00", "total": "159,79", "payment": "Cartão de Débito",
    },
    "receipt-2-photo": {
        "shop": "LOJA EXEMPLO DE ELETRO LTDA", "cnpj": "98.765.432/0001-00", "date": "28/08/2026 15:07",
        "items": [
            ("TELEVISOR 50 POL", "1", "UN", "2.499,00", "2.499,00"),
            ("SUPORTE DE PAREDE", "1", "UN", "129,90", "129,90"),
            ("CABO HDMI 2M", "2", "UN", "34,90", "69,80"),
        ],
        "subtotal": "2.698,70", "discount": "150,00", "total": "2.548,70",
        "payment": "Cartão de Crédito 10x de 254,87",
    },
}


def font(path, size):
    return ImageFont.truetype(str(path), size)


def page(w=1131, h=1600):
    im = Image.new("RGB", (w, h), PAPER)
    return im, ImageDraw.Draw(im)


def notice(d, w, h):
    d.text((w // 2, h - 40), "DOCUMENTO FICTÍCIO · ai-bench", font=font(SANS, 20), fill=GREY, anchor="mm")


def header(d, w, title, subtitle):
    d.rectangle((0, 0, w, 120), fill=(232, 236, 240))
    d.text((60, 38), title, font=font(SANS_BOLD, 38), fill=INK)
    d.text((60, 86), subtitle, font=font(SANS, 22), fill=GREY)


def body_composition(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Relatório de Composição Corporal", "Bioimpedância · Analisador genérico BC-100 (fictício)")
    f, fb = font(SANS, 28), font(SANS_BOLD, 28)
    d.text((60, 160), f"Nome: {PATIENT}", font=f, fill=INK)
    d.text((60, 205), f"Data: {data['date']}    Idade: {data['age']} anos    Altura: {data['height_cm']} cm",
           font=f, fill=INK)
    rows = [("Peso", f"{data['weight_kg']:.1f}".replace(".", ","), "kg"),
            ("IMC", f"{data['bmi']:.1f}".replace(".", ","), "kg/m²".replace("²", "2")),
            ("Gordura corporal", f"{data['fat_pct']:.1f}".replace(".", ","), "%"),
            ("Massa muscular esquelética", f"{data['muscle_kg']:.1f}".replace(".", ","), "kg"),
            ("Água corporal total", f"{data['water_l']:.1f}".replace(".", ","), "L"),
            ("Nível de gordura visceral", str(data["visceral"]), "nível"),
            ("Taxa metabólica basal", f"{data['bmr_kcal']:,}".replace(",", "."), "kcal")]
    y = 300
    d.line((60, y - 20, w - 60, y - 20), fill=GREY, width=2)
    for label, value, unit in rows:
        d.text((60, y), label, font=f, fill=INK)
        d.text((760, y), value, font=fb, fill=INK, anchor="ra")
        d.text((790, y), unit, font=f, fill=GREY)
        y += 70
        d.line((60, y - 18, w - 60, y - 18), fill=(220, 220, 220), width=1)
    d.text((60, y + 30), "Valores estimados por bioimpedância elétrica. Não substitui avaliação profissional.",
           font=font(SANS, 20), fill=GREY)
    notice(d, w, h)
    return im


def blood_panel(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Laboratório Exemplo de Análises Clínicas", "Laudo de exames · documento fictício")
    f = font(SANS, 24)
    d.text((60, 150), f"Paciente: {PATIENT}    CPF: {CPF}", font=f, fill=INK)
    d.text((60, 188), f"Data da coleta: {data['date']}    Material: sangue", font=f, fill=INK)
    m, mb = font(MONO, 25), font(MONO_BOLD, 25)
    cols = (60, 430, 610, 800)
    y, section = 250, None
    for sec, name, result, unit, ref in data["rows"]:
        if sec != section:
            section = sec
            y += 20
            d.text((60, y), sec, font=mb, fill=INK)
            y += 42
            for x, t in zip(cols, ("Exame", "Resultado", "Unidade", "Valores de referência")):
                d.text((x, y), t, font=font(MONO, 21), fill=GREY)
            y += 34
            d.line((60, y, w - 60, y), fill=GREY, width=1)
            y += 10
        d.text((cols[0], y), name, font=m, fill=INK)
        d.text((cols[1], y), result, font=mb, fill=INK)
        d.text((cols[2], y), unit, font=m, fill=INK)
        d.text((cols[3], y), ref, font=m, fill=INK)
        y += 44
    d.text((60, y + 30), "Liberado eletronicamente. Valores de referência para adultos.", font=font(SANS, 20),
           fill=GREY)
    notice(d, w, h)
    return im


def prescription(data):
    im, d = page()
    w, h = im.size
    d.text((w // 2, 90), "Dra. Exemplo Fictícia", font=font(SANS_BOLD, 40), fill=INK, anchor="mm")
    d.text((w // 2, 140), "Clínica Médica · CRM 000000 (fictício)", font=font(SANS, 24), fill=GREY, anchor="mm")
    d.line((60, 190, w - 60, 190), fill=GREY, width=2)
    f, fb = font(SANS, 28), font(SANS_BOLD, 30)
    d.text((60, 230), f"Paciente: {PATIENT}", font=f, fill=INK)
    d.text((60, 300), "Uso oral", font=fb, fill=INK)
    y = 370
    for i, (drug, amount, how) in enumerate(data["items"], 1):
        d.text((60, y), f"{i}. {drug}", font=fb, fill=INK)
        d.text((w - 60, y), amount, font=f, fill=INK, anchor="ra")
        y += 50
        for line in wrap(how, f, w - 180, d):
            d.text((100, y), line, font=f, fill=INK)
            y += 42
        y += 40
    d.text((60, h - 260), f"Data: {data['date']}", font=f, fill=INK)
    d.line((w - 460, h - 190, w - 60, h - 190), fill=INK, width=2)
    d.text((w - 260, h - 165), "Assinatura e carimbo", font=font(SANS, 22), fill=GREY, anchor="mm")
    notice(d, w, h)
    return im


def handwritten_prescription(data):
    im, d = page()
    w, h = im.size
    d.text((w // 2, 80), "Consultório Exemplo · receituário", font=font(SANS, 26), fill=GREY, anchor="mm")
    d.line((60, 120, w - 60, 120), fill=GREY, width=2)
    hf, hfb = font(HAND, 54), font(HAND, 60)
    d.text((70, 170), f"Para: {PATIENT}", font=hf, fill=(30, 40, 110))
    y = 300
    for i, (drug, how) in enumerate(data["items"], 1):
        d.text((70, y), f"{i}) {drug}", font=hfb, fill=(30, 40, 110))
        y += 80
        for line in wrap(how, hf, w - 200, d):
            d.text((130, y), line, font=hf, fill=(30, 40, 110))
            y += 66
        y += 60
    d.text((70, h - 300), data["date"], font=hf, fill=(30, 40, 110))
    d.text((w - 420, h - 230), "Dra. Exemplo", font=font(HAND, 64), fill=(30, 40, 110))
    d.text((w - 420, h - 150), "CRM 000000 (fictício)", font=font(SANS, 22), fill=GREY)
    notice(d, w, h)
    return im


def meal_plan(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Plano Alimentar", "Nutricionista Exemplo · CRN 00000 (fictício)")
    f, fb = font(SANS, 25), font(SANS_BOLD, 27)
    d.text((60, 150), f"Paciente: {PATIENT}", font=f, fill=INK)
    d.text((60, 190), f"Meta: {data['kcal']} kcal/dia    Água: {data['water_l']} L/dia", font=f, fill=INK)
    y = 260
    for meal, time, foods in data["meals"]:
        d.rectangle((60, y, w - 60, y + 46), fill=(236, 242, 236))
        d.text((76, y + 8), f"{meal} — {time}", font=fb, fill=INK)
        y += 60
        for item in foods:
            d.text((90, y), f"• {item}", font=f, fill=INK)
            y += 38
        y += 22
    notice(d, w, h)
    return im


def receipt(data):
    w = 640
    im, d = page(w, 1500)
    m, mb, ms = font(MONO, 24), font(MONO_BOLD, 24), font(MONO, 20)
    y = 40
    for line, f in ((data["shop"], mb), (f"CNPJ {data['cnpj']}", ms), ("RUA EXEMPLO, 100 - CENTRO", ms),
                    ("DOCUMENTO AUXILIAR DA NOTA FISCAL", ms), ("DE CONSUMIDOR ELETRONICA (FICTICIO)", ms)):
        d.text((w // 2, y), line, font=f, fill=INK, anchor="ma")
        y += 32
    y += 10
    d.text((30, y), "-" * 44, font=ms, fill=INK)
    y += 30
    d.text((30, y), "# DESCRICAO", font=ms, fill=INK)
    d.text((w - 30, y), "VL.TOTAL", font=ms, fill=INK, anchor="ra")
    y += 30
    for i, (desc, qty, unit, price, total) in enumerate(data["items"], 1):
        d.text((30, y), f"{i:03d} {desc}", font=m, fill=INK)
        y += 32
        d.text((70, y), f"{qty} {unit} x {price}", font=m, fill=INK)
        d.text((w - 30, y), total, font=m, fill=INK, anchor="ra")
        y += 38
    d.text((30, y), "-" * 44, font=ms, fill=INK)
    y += 34
    for label, value, f in (("QTD. TOTAL DE ITENS", str(len(data["items"])), m),
                            ("VALOR TOTAL R$", data["subtotal"], m), ("DESCONTO R$", data["discount"], m),
                            ("VALOR A PAGAR R$", data["total"], mb)):
        d.text((30, y), label, font=f, fill=INK)
        d.text((w - 30, y), value, font=f, fill=INK, anchor="ra")
        y += 36
    y += 10
    d.text((30, y), "FORMA DE PAGAMENTO", font=m, fill=INK)
    y += 34
    d.text((30, y), data["payment"], font=m, fill=INK)
    y += 50
    d.text((30, y), f"EMISSAO: {data['date']}", font=ms, fill=INK)
    y += 30
    d.text((30, y), f"CONSUMIDOR: {PATIENT.upper()}", font=ms, fill=INK)
    y += 30
    d.text((30, y), f"CPF: {CPF}", font=ms, fill=INK)
    y += 60
    im = im.crop((0, 0, w, max(y + 60, 900)))
    notice(ImageDraw.Draw(im), *im.size)
    return im


def wrap(text, f, width, d):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if d.textlength(trial, font=f) <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line]


def photo(im, rng, angle):
    """A phone photo of the paper: on a darker table, slightly rotated, uneven light, a little noise and blur."""
    w, h = im.size
    pad = int(max(w, h) * 0.06)
    table = Image.new("RGB", (w + 2 * pad, h + 2 * pad), (88, 80, 72))
    table.paste(im, (pad, pad))
    shot = table.rotate(angle, resample=Image.BICUBIC, fillcolor=(88, 80, 72))
    tw, th = shot.size
    # a soft shadow from the top-left corner to the bottom-right one
    shade = Image.linear_gradient("L").resize((tw, th)).rotate(35, expand=False)
    shot = Image.composite(shot, Image.new("RGB", shot.size, (40, 38, 36)), shade.point(lambda v: 255 - v // 3))
    noise = Image.frombytes("L", shot.size, rng.randbytes(tw * th)).point(lambda v: 118 + v // 16)
    shot = Image.blend(shot, Image.merge("RGB", (noise,) * 3), 0.08)
    return shot.filter(ImageFilter.GaussianBlur(0.8))


def fit(im, longest=1600, shortest=600):
    w, h = im.size
    scale = min(1.0, longest / max(w, h))
    im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS) if scale < 1 else im
    assert min(im.size) >= shortest, im.size
    return im


def main(out_dir=ROOT / "cases" / "docs"):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    images = {
        "body-composition-1": body_composition(DOCS["body-composition-1"]),
        "blood-panel-1": blood_panel(DOCS["blood-panel-1"]),
        "prescription-1": prescription(DOCS["prescription-1"]),
        "prescription-2-handwritten": handwritten_prescription(DOCS["prescription-2-handwritten"]),
        "meal-plan-1": meal_plan(DOCS["meal-plan-1"]),
        "receipt-1": receipt(DOCS["receipt-1"]),
    }
    images["blood-panel-1-photo"] = photo(images["blood-panel-1"], rng, 3.0)
    images["receipt-2-photo"] = photo(receipt(DOCS["receipt-2-photo"]), rng, -4.0)
    written = []
    for name, im in sorted(images.items()):
        path = out_dir / f"{name}.png"
        fit(im).save(path, optimize=True)
        written.append(path)
    return written


if __name__ == "__main__":
    for p in main(*sys.argv[1:]):
        print(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p)
