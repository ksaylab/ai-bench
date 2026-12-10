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

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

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
    "body-composition-2": {  # two visits side by side, the newest on the left, the columns named only by date
        "age": 41, "height_cm": 172,
        "visits": ("12/09/2026", "14/03/2026"),
        "rows": [  # (label, unit, newest, previous)
            ("Peso", "kg", "75,9", "78,4"),
            ("IMC", "kg/m2", "25,7", "26,5"),
            ("Gordura corporal", "%", "22,8", "24,6"),
            ("Massa de gordura", "kg", "17,3", "19,3"),
            ("Massa muscular esquelética", "kg", "34,0", "33,1"),
            ("Água corporal total", "L", "44,1", "43,2"),
            ("Nível de gordura visceral", "nível", "8", "9"),
            ("Taxa metabólica basal", "kcal", "1.712", "1.684"),
        ],
    },
    "blood-panel-2-photo": {  # the current result next to the previous one; counts in x10³/µL
        "date": "18/09/2026", "previous": "02/04/2026",
        "rows": [  # (analyte, result, previous, unit, reference)
            ("Hemoglobina", "14,2", "13,9", "g/dL", "13,0 a 17,0"),
            ("Leucócitos", "11,26", "7,84", "x10³/µL", "3,50 a 10,50"),
            ("Plaquetas", "137", "248", "x10³/µL", "150 a 450"),
            ("Glicose", "96", "104", "mg/dL", "70 a 99"),
            ("Colesterol total", "186", "212", "mg/dL", "inferior a 190"),
            ("HDL", "38", "48", "mg/dL", "superior a 40"),
            ("Triglicerídeos", "162", "131", "mg/dL", "inferior a 150"),
            ("Creatinina", "1,08", "0,94", "mg/dL", "0,70 a 1,30"),
            ("TSH", "4,12", "2,31", "µUI/mL", "0,45 a 4,50"),
            ("Ferritina", "18", "64", "ng/mL", "30 a 400"),
        ],
        "out_of_range": ["Leucócitos", "Plaquetas", "HDL", "Triglicerídeos", "Ferritina"],
    },
    "prescription-3-handwritten": {
        "date": "19/09/2026",
        "items": [
            ("Prednisolona 20 mg", "Tomar 1 e ½ comprimido pela manhã, por 5 dias."),
            ("Dipirona 1 g", "Tomar 1 comprimido de 6/6 h se dor ou febre. Não passar de 4 comprimidos por dia."),
            ("Azitromicina 500 mg", "Tomar 1 comprimido 1 vez ao dia, por 3 dias."),
        ],
    },
    "receipt-3-photo": {  # a long, faded thermal receipt: no item count, item discounts, cash with change
        "shop": "SUPERMERCADO EXEMPLO DO BAIRRO LTDA", "cnpj": "45.678.901/0001-00", "date": "20/09/2026 09:58",
        "items": [  # (description, quantity, unit, unit price, line total, item discount)
            ("PAO FRANCES KG", "0,612", "KG", "14,90", "9,12", ""),
            ("LEITE UHT INTEGRAL 1L", "6", "UN", "5,29", "31,74", "3,00"),
            ("OVOS BRANCOS DZ", "2", "UN", "12,90", "25,80", ""),
            ("TOMATE KG", "1,148", "KG", "7,49", "8,60", ""),
            ("DETERGENTE 500ML", "3", "UN", "2,79", "8,37", ""),
            ("QUEIJO MUSSARELA KG", "0,356", "KG", "49,90", "17,76", "1,78"),
            ("REFRIGERANTE 2L", "2", "UN", "9,49", "18,98", ""),
            ("PAPEL HIGIENICO 12UN", "1", "UN", "22,90", "22,90", "4,00"),
            ("CAFE TORRADO 500G", "1", "UN", "19,90", "19,90", ""),
        ],
        "subtotal": "163,17", "discounts": "8,78", "total": "154,39",
        "payments": [("PIX", "50,00"), ("DINHEIRO", "110,00")], "change": "5,61",
    },
    "meal-plan-2": {  # a week in a table: days as columns, lunch and dinner as rows
        "days": ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"),
        "rows": [
            ("Almoço", ["Frango 120 g", "Carne moída 100 g", "Peixe 150 g", "Frango 120 g", "Omelete 2 ovos",
                        "Carne 120 g", "Livre"]),
            ("Jantar", ["Peixe 150 g", "Frango 100 g", "Sopa de legumes", "Peixe 150 g", "Frango 100 g",
                        "Omelete 2 ovos", "Peixe 130 g"]),
        ],
    },
    "body-composition-3": {  # segmental: five segments with lean mass, fat mass and fat %
        "date": "05/10/2026",
        "rows": [  # (segment, lean kg, fat kg, fat %)
            ("Braço direito", "3,12", "0,98", "23,9"),
            ("Braço esquerdo", "3,05", "1,04", "25,4"),
            ("Tronco", "25,8", "9,6", "27,1"),
            ("Perna direita", "9,41", "3,02", "24,3"),
            ("Perna esquerda", "9,36", "3,11", "24,9"),
        ],
    },
    "blood-panel-3": {  # a full blood count, small print, indices with similar names
        "date": "06/10/2026",
        "red": [  # (analyte, result, unit, reference)
            ("Hemácias", "4,48", "milhões/mm³", "4,30 a 5,70"),
            ("Hemoglobina", "13,6", "g/dL", "13,0 a 17,0"),
            ("Hematócrito", "40,2", "%", "39,0 a 50,0"),
            ("VCM", "89,7", "fL", "80,0 a 100,0"),
            ("HCM", "30,4", "pg", "27,0 a 32,0"),
            ("CHCM", "33,8", "g/dL", "31,5 a 36,0"),
            ("RDW", "13,1", "%", "11,5 a 15,0"),
        ],
        "white_total": "6.920",
        "white": [  # (cell, %, /mm³)
            ("Neutrófilos", "58,2", "4.027"), ("Linfócitos", "31,4", "2.173"), ("Monócitos", "7,1", "491"),
            ("Eosinófilos", "2,9", "201"), ("Basófilos", "0,4", "28"),
        ],
        "platelets": "231.000", "mpv": "10,2",
    },
    "prescription-4": {
        "date": "07/10/2026",
        "items": [
            ("Losartana potássica 50 mg", "30 comprimidos", "Tomar 1 comprimido pela manhã."),
            ("Hidroclorotiazida 25 mg", "30 comprimidos", "Tomar 1 comprimido pela manhã."),
            ("Sinvastatina 20 mg", "30 comprimidos", "Tomar 1 comprimido à noite."),
            ("Metformina 850 mg", "60 comprimidos", "Tomar 1 comprimido após o almoço e 1 após o jantar."),
        ],
    },
    "receipt-4": {  # a long digital receipt
        "shop": "ATACADO EXEMPLO DISTRIBUIDORA LTDA", "cnpj": "23.456.789/0001-00", "date": "08/10/2026 11:26",
        "items": [
            ("ARROZ BRANCO 5KG", "1", "UN", "24,90", "24,90"),
            ("FEIJAO PRETO 1KG", "2", "UN", "7,89", "15,78"),
            ("MACARRAO ESPAGUETE 500G", "3", "UN", "4,29", "12,87"),
            ("MOLHO DE TOMATE 340G", "4", "UN", "2,99", "11,96"),
            ("OLEO DE SOJA 900ML", "2", "UN", "7,49", "14,98"),
            ("ACUCAR REFINADO 1KG", "1", "UN", "4,99", "4,99"),
            ("SAL REFINADO 1KG", "1", "UN", "2,49", "2,49"),
            ("FARINHA DE TRIGO 1KG", "2", "UN", "5,39", "10,78"),
            ("BISCOITO CREAM CRACKER", "3", "UN", "3,79", "11,37"),
            ("IOGURTE NATURAL 170G", "6", "UN", "2,69", "16,14"),
            ("PEITO DE FRANGO KG", "1,284", "KG", "19,90", "25,55"),
            ("CENOURA KG", "0,742", "KG", "4,99", "3,70"),
            ("SABAO EM PO 1,6KG", "1", "UN", "21,90", "21,90"),
            ("AGUA SANITARIA 2L", "1", "UN", "6,49", "6,49"),
            ("ESPONJA DUPLA FACE 4UN", "1", "UN", "5,99", "5,99"),
        ],
        "subtotal": "189,89", "discount": "0,00", "total": "189,89", "payment": "PIX",
    },
    "prescription-5-stamp-photo": {  # printed; the doctor's stamp lands on the first item's directions
        "date": "09/10/2026",
        "items": [
            ("Amoxicilina + clavulanato 875 mg + 125 mg", "14 comprimidos",
             "Tomar 1 comprimido de 12 em 12 horas, por 7 dias."),
            ("Loratadina 10 mg", "12 comprimidos", "Tomar 1 comprimido ao dia, por 12 dias."),
        ],
    },
    "body-composition-4-printout-photo": {  # the narrow strip a bathroom-style scale prints, photographed
        "date": "10/10/2026 07:41",
        "rows": [("PESO", "82,7 kg"), ("GORDURA", "28,9 %"), ("AGUA", "50,3 %"), ("MUSCULO", "55,8 kg"),
                 ("OSSO", "3,0 kg"), ("GORD. VISCERAL", "11"), ("TMB", "1.763 kcal"), ("IDADE METAB.", "47")],
    },
    "blood-panel-4-lowres": {  # sent through a messaging app: small and compressed
        "date": "11/10/2026",
        "rows": [
            ("BIOQUÍMICA", "Ureia", "38", "mg/dL", "15 a 45"),
            ("BIOQUÍMICA", "Creatinina", "1,12", "mg/dL", "0,70 a 1,30"),
            ("BIOQUÍMICA", "Ácido úrico", "6,8", "mg/dL", "3,4 a 7,0"),
            ("BIOQUÍMICA", "Sódio", "139", "mEq/L", "136 a 145"),
            ("BIOQUÍMICA", "Potássio", "4,6", "mEq/L", "3,5 a 5,1"),
            ("BIOQUÍMICA", "TGO", "27", "U/L", "até 40"),
            ("BIOQUÍMICA", "TGP", "34", "U/L", "até 41"),
            ("BIOQUÍMICA", "Gama GT", "41", "U/L", "8 a 61"),
            ("BIOQUÍMICA", "Ferritina", "112", "ng/mL", "30 a 400"),
            ("BIOQUÍMICA", "Vitamina B12", "386", "pg/mL", "200 a 900"),
            ("BIOQUÍMICA", "TSH", "1,87", "µUI/mL", "0,45 a 4,50"),
            ("BIOQUÍMICA", "T4 livre", "1,21", "ng/dL", "0,70 a 1,80"),
        ],
    },
    "meal-plan-3-handwritten": {
        "lines": ["Café (7h): 1 pão francês (50g) + 1 fatia de queijo (30g)",
                  "Almoço (12h30): arroz 90g, feijão 70g, carne 110g, salada",
                  "Lanche (15h30): 1 iogurte natural (170g)",
                  "Jantar (19h): omelete de 2 ovos + legumes"],
    },
    "body-composition-5-handwritten-form": {  # a printed form filled in by hand
        "date": "13/10/2026",
        "fields": [("Peso (kg)", "64,3"), ("Altura (m)", "1,63"), ("Cintura (cm)", "78,5"), ("Quadril (cm)", "98"),
                   ("Gordura corporal (%)", "29,4"), ("Braço relaxado (cm)", "28,5")],
    },
    "receipt-5-perspective": {  # a bakery receipt, folded and photographed at an angle
        "shop": "PADARIA EXEMPLO LTDA", "cnpj": "34.567.890/0001-00", "date": "14/10/2026 08:12",
        "items": [
            ("PAO DE QUEIJO KG", "0,318", "KG", "39,90", "12,69"),
            ("CAFE EXPRESSO", "2", "UN", "6,50", "13,00"),
            ("SUCO LARANJA 500ML", "1", "UN", "9,90", "9,90"),
            ("BOLO FATIA", "1", "UN", "8,50", "8,50"),
            ("PAO FRANCES KG", "0,455", "KG", "15,90", "7,23"),
        ],
        "subtotal": "51,32", "discount": "0,00", "total": "51,32", "payment": "Cartão de Crédito",
    },
    "prescription-6-cursive-photo": {  # handwritten, photographed in poor light
        "date": "15/10/2026",
        "items": [
            ("Cefalexina 500 mg", "1 cápsula de 6/6 h por 10 dias."),
            ("Ibuprofeno 600 mg", "1 comprimido de 8/8 h por 3 dias, se dor."),
        ],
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


def receipt(data, w=640):
    im, d = page(w, 2600)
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


def body_composition_compare(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Relatório de Composição Corporal", "Bioimpedância · comparativo · Analisador genérico BC-100 (fictício)")
    f, fb, fs = font(SANS, 26), font(SANS_BOLD, 26), font(SANS, 22)
    d.text((60, 160), f"Nome: {PATIENT}", font=f, fill=INK)
    d.text((60, 202), f"Idade: {data['age']} anos    Altura: {data['height_cm']} cm", font=f, fill=INK)
    cols = (720, 930)
    y = 290
    d.text((60, y), "Medida", font=fs, fill=GREY)
    for x, visit in zip(cols, data["visits"]):
        d.text((x, y), visit, font=fb, fill=INK, anchor="ra")
    y += 50
    d.line((60, y - 10, w - 60, y - 10), fill=GREY, width=2)
    for label, unit, new, old in data["rows"]:
        d.text((60, y), f"{label} ({unit})", font=f, fill=INK)
        d.text((cols[0], y), new, font=fb, fill=INK, anchor="ra")
        d.text((cols[1], y), old, font=f, fill=INK, anchor="ra")
        y += 64
        d.line((60, y - 16, w - 60, y - 16), fill=(220, 220, 220), width=1)
    d.text((60, y + 30), "Valores estimados por bioimpedância elétrica. Não substitui avaliação profissional.",
           font=font(SANS, 20), fill=GREY)
    notice(d, w, h)
    return im


def blood_panel_compare(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Laboratório Exemplo de Análises Clínicas", "Laudo de exames · documento fictício")
    f = font(SANS, 24)
    d.text((60, 150), f"Paciente: {PATIENT}    CPF: {CPF}", font=f, fill=INK)
    d.text((60, 188), f"Data da coleta: {data['date']}    Material: sangue", font=f, fill=INK)
    m, mb, ms = font(MONO, 23), font(MONO_BOLD, 23), font(MONO, 19)
    cols = (60, 360, 520, 690, 840)
    y = 270
    for x, t in zip(cols, ("Exame", "Resultado", f"Anterior", "Unidade", "Referência")):
        d.text((x, y), t, font=ms, fill=GREY)
    d.text((cols[2], y + 24), data["previous"], font=ms, fill=GREY)
    y += 62
    d.line((60, y, w - 60, y), fill=GREY, width=1)
    y += 14
    for name, result, previous, unit, ref in data["rows"]:
        d.text((cols[0], y), name, font=m, fill=INK)
        d.text((cols[1], y), result, font=mb, fill=INK)
        d.text((cols[2], y), previous, font=m, fill=GREY)
        d.text((cols[3], y), unit, font=m, fill=INK)
        d.text((cols[4], y), ref, font=ms, fill=INK)
        y += 46
    d.text((60, y + 30), "Liberado eletronicamente. Valores de referência para adultos.", font=font(SANS, 20),
           fill=GREY)
    notice(d, w, h)
    return im


def thermal_receipt(data):
    """A thermal-printer receipt: narrow, grey ink, no item count printed, item discounts on their own line."""
    w, ink = 600, (70, 70, 74)
    im, d = page(w, 1700)
    m, mb, ms = font(MONO, 22), font(MONO_BOLD, 22), font(MONO, 18)
    y = 36
    for line, f in ((data["shop"], mb), (f"CNPJ {data['cnpj']}", ms), ("AV. EXEMPLO, 2000 - JARDIM", ms),
                    ("DOCUMENTO AUXILIAR DA NOTA FISCAL", ms), ("DE CONSUMIDOR ELETRONICA (FICTICIO)", ms)):
        d.text((w // 2, y), line, font=f, fill=ink, anchor="ma")
        y += 28
    y += 8
    d.text((24, y), "-" * 46, font=ms, fill=ink)
    y += 26
    d.text((24, y), "# COD DESCRICAO  QTD UN x VL.UNIT", font=ms, fill=ink)
    d.text((w - 24, y), "VL.ITEM", font=ms, fill=ink, anchor="ra")
    y += 28
    for i, (desc, qty, unit, price, total, disc) in enumerate(data["items"], 1):
        d.text((24, y), f"{i:03d} {7890000 + 37 * i} {desc}", font=m, fill=ink)
        y += 28
        d.text((64, y), f"{qty} {unit} x {price}", font=m, fill=ink)
        d.text((w - 24, y), total, font=m, fill=ink, anchor="ra")
        y += 30
        if disc:
            d.text((64, y), "DESCONTO NO ITEM", font=ms, fill=ink)
            d.text((w - 24, y), f"-{disc}", font=m, fill=ink, anchor="ra")
            y += 30
    d.text((24, y), "-" * 46, font=ms, fill=ink)
    y += 30
    rows = [("SUBTOTAL R$", data["subtotal"], m), ("DESCONTOS R$", data["discounts"], m),
            ("TOTAL R$", data["total"], mb)]
    rows += [(name, value, m) for name, value in data["payments"]] + [("TROCO R$", data["change"], m)]
    for label, value, f in rows:
        d.text((24, y), label, font=f, fill=ink)
        d.text((w - 24, y), value, font=f, fill=ink, anchor="ra")
        y += 32
    y += 16
    d.text((24, y), f"EMISSAO: {data['date']}", font=ms, fill=ink)
    y += 28
    d.text((24, y), "CONSUMIDOR NAO IDENTIFICADO", font=ms, fill=ink)
    y += 60
    im = im.crop((0, 0, w, y + 60))
    notice(ImageDraw.Draw(im), *im.size)
    # thermal paper fades unevenly: lighter towards the bottom
    fade = Image.linear_gradient("L").resize(im.size).point(lambda v: 255 - v // 4)
    return Image.composite(im, Image.new("RGB", im.size, PAPER), fade)


def meal_plan_week(data):
    im, d = page(1600, 900)
    w, h = im.size
    header(d, w, "Cardápio da Semana", "Nutricionista Exemplo · CRN 00000 (fictício) · proteína de cada refeição")
    f, fb = font(SANS, 22), font(SANS_BOLD, 24)
    d.text((60, 150), f"Paciente: {PATIENT}", font=font(SANS, 24), fill=INK)
    x0, cw, y0, rh = 210, 190, 230, 150
    for i, day in enumerate(data["days"]):
        d.rectangle((x0 + i * cw, y0, x0 + (i + 1) * cw, y0 + 50), fill=(236, 242, 236), outline=GREY)
        d.text((x0 + i * cw + cw // 2, y0 + 25), day, font=fb, fill=INK, anchor="mm")
    for r, (meal, cells) in enumerate(data["rows"]):
        top = y0 + 50 + r * rh
        d.rectangle((60, top, x0, top + rh), outline=GREY)
        d.text((76, top + rh // 2), meal, font=fb, fill=INK, anchor="lm")
        for i, cell in enumerate(cells):
            d.rectangle((x0 + i * cw, top, x0 + (i + 1) * cw, top + rh), outline=GREY)
            for k, line in enumerate(wrap(cell, f, cw - 24, d)):
                d.text((x0 + i * cw + 12, top + 40 + k * 32), line, font=f, fill=INK)
    d.text((60, y0 + 50 + 2 * rh + 40), "Acompanhamentos livres: salada, legumes, arroz integral (4 colheres) e feijão "
           "(1 concha).", font=f, fill=GREY)
    notice(d, w, h)
    return im


def body_composition_segments(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Composição Corporal Segmentar", "Bioimpedância · Analisador genérico BC-300 (fictício)")
    f, fs, fb = font(SANS, 22), font(SANS, 19), font(SANS_BOLD, 22)
    d.text((60, 150), f"Nome: {PATIENT}    Data: {data['date']}", font=f, fill=INK)
    cols = (60, 470, 680, 890)
    y = 230
    for x, t in zip(cols, ("Segmento", "Massa magra (kg)", "Gordura (kg)", "Gordura (%)")):
        d.text((x, y), t, font=fs, fill=GREY)
    y += 40
    d.line((60, y, w - 60, y), fill=GREY, width=1)
    y += 12
    for seg, lean, fat, pct in data["rows"]:
        d.text((cols[0], y), seg, font=f, fill=INK)
        for x, v in zip(cols[1:], (lean, fat, pct)):
            d.text((x, y), v, font=fb, fill=INK)
        y += 46
    d.text((60, y + 24), "Massa magra = massa livre de gordura do segmento. Valores estimados.", font=fs, fill=GREY)
    notice(d, w, h)
    return im


def blood_count_full(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Laboratório Exemplo de Análises Clínicas", "Hemograma completo · documento fictício")
    f, m, mb, ms = font(SANS, 21), font(MONO, 20), font(MONO_BOLD, 20), font(MONO, 17)
    d.text((60, 145), f"Paciente: {PATIENT}    CPF: {CPF}    Coleta: {data['date']}", font=f, fill=INK)
    y = 205
    d.text((60, y), "ERITROGRAMA", font=mb, fill=INK)
    y += 34
    cols = (60, 360, 520, 700)
    for x, t in zip(cols, ("Exame", "Resultado", "Unidade", "Referência")):
        d.text((x, y), t, font=ms, fill=GREY)
    y += 30
    for name, result, unit, ref in data["red"]:
        d.text((cols[0], y), name, font=m, fill=INK)
        d.text((cols[1], y), result, font=mb, fill=INK)
        d.text((cols[2], y), unit, font=m, fill=INK)
        d.text((cols[3], y), ref, font=m, fill=INK)
        y += 34
    y += 20
    d.text((60, y), f"LEUCOGRAMA    Leucócitos: {data['white_total']} /mm³", font=mb, fill=INK)
    y += 34
    for x, t in zip((60, 360, 560), ("Célula", "Relativo (%)", "Absoluto (/mm³)")):
        d.text((x, y), t, font=ms, fill=GREY)
    y += 30
    for cell, pct, absolute in data["white"]:
        d.text((60, y), cell, font=m, fill=INK)
        d.text((360, y), pct, font=mb, fill=INK)
        d.text((560, y), absolute, font=mb, fill=INK)
        y += 34
    y += 20
    d.text((60, y), f"PLAQUETAS  {data['platelets']} /mm³      VPM  {data['mpv']} fL", font=mb, fill=INK)
    notice(d, w, h)
    return im


def prescription(data):
    im, d = page()
    w, h = im.size
    d.text((w // 2, 90), "Dra. Exemplo Fictícia", font=font(SANS_BOLD, 40), fill=INK, anchor="mm")
    d.text((w // 2, 140), "Clínica Médica · CRM 000000 (fictício)", font=font(SANS, 24), fill=GREY, anchor="mm")
    d.line((60, 190, w - 60, 190), fill=GREY, width=2)
    f, fb = font(SANS, 26), font(SANS_BOLD, 27)
    d.text((60, 230), f"Paciente: {PATIENT}", font=f, fill=INK)
    d.text((60, 290), "Uso oral", font=fb, fill=INK)
    y, where = 350, []
    for i, (drug, amount, how) in enumerate(data["items"], 1):
        d.text((60, y), f"{i}. {drug}", font=fb, fill=INK)
        d.text((w - 60, y), amount, font=f, fill=INK, anchor="ra")
        y += 46
        where.append(y)
        for line in wrap(how, f, w - 180, d):
            d.text((100, y), line, font=f, fill=INK)
            y += 38
        y += 34
    d.text((60, h - 260), f"Data: {data['date']}", font=f, fill=INK)
    d.line((w - 460, h - 190, w - 60, h - 190), fill=INK, width=2)
    d.text((w - 260, h - 165), "Assinatura e carimbo", font=font(SANS, 22), fill=GREY, anchor="mm")
    notice(d, w, h)
    return im, where


def stamp(im, center, angle=-14):
    """A round blue rubber stamp, half transparent, over whatever is printed there."""
    size = 360
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    blue = (35, 60, 170, 150)
    d.ellipse((10, 10, size - 10, size - 10), outline=blue, width=8)
    d.ellipse((40, 40, size - 40, size - 40), outline=blue, width=3)
    for dy, text, size_pt in ((-40, "CLÍNICA EXEMPLO", 30), (0, "Dra. Exemplo", 34), (40, "CRM 000000", 30)):
        d.text((size // 2, size // 2 + dy), text, font=font(SANS_BOLD, size_pt), fill=blue, anchor="mm")
    layer = layer.rotate(angle, resample=Image.BICUBIC)
    out = im.convert("RGBA")
    out.alpha_composite(layer, (center[0] - size // 2, center[1] - size // 2))
    return out.convert("RGB")


def scale_printout(data):
    w = 520
    im, d = page(w, 900)
    m, mb, ms = font(MONO, 26), font(MONO_BOLD, 28), font(MONO, 20)
    y = 40
    d.text((w // 2, y), "BALANCA BC-50 (FICTICIA)", font=mb, fill=INK, anchor="ma")
    y += 44
    d.text((w // 2, y), data["date"], font=ms, fill=INK, anchor="ma")
    y += 40
    d.text((30, y), "-" * 38, font=ms, fill=INK)
    y += 34
    for label, value in data["rows"]:
        d.text((30, y), label, font=m, fill=INK)
        d.text((w - 30, y), value, font=mb, fill=INK, anchor="ra")
        y += 48
    d.text((30, y), "-" * 38, font=ms, fill=INK)
    y += 60
    im = im.crop((0, 0, w, max(y + 60, 760)))
    notice(ImageDraw.Draw(im), *im.size)
    return im


def low_resolution(im, width=430, quality=22):
    """Sent through a messaging app: shrunk, compressed hard, then shown at a readable size again."""
    import io
    w, h = im.size
    small = im.resize((width, round(h * width / w)), Image.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).convert("RGB").resize((w * 9 // 10, h * 9 // 10), Image.BILINEAR)


def handwritten_meal_plan(data):
    im, d = page()
    w, h = im.size
    for y in range(240, h - 200, 70):  # ruled paper
        d.line((60, y + 58, w - 60, y + 58), fill=(200, 210, 230), width=2)
    hf = font(HAND, 50)
    blue = (30, 40, 110)
    d.text((70, 130), "Plano alimentar - Nutri Exemplo", font=font(HAND, 60), fill=blue)
    y = 240
    for line in data["lines"]:
        for part in wrap(line, hf, w - 160, d):
            d.text((80, y), part, font=hf, fill=blue)
            y += 70
        y += 70
    d.text((w // 2, h - 120), "CRN 00000 (fictício)", font=font(SANS, 22), fill=GREY, anchor="mm")
    notice(d, w, h)
    return im


def handwritten_form(data):
    im, d = page()
    w, h = im.size
    header(d, w, "Ficha de Avaliação Física", "Consultório Exemplo · preencher à caneta (fictício)")
    f, hf = font(SANS, 26), font(HAND, 58)
    blue = (30, 40, 110)
    d.text((60, 160), f"Nome: {PATIENT}", font=f, fill=INK)
    d.text((60, 205), "Data:", font=f, fill=INK)
    d.text((150, 188), data["date"], font=hf, fill=blue)
    y = 300
    for label, value in data["fields"]:
        d.text((60, y), label, font=f, fill=INK)
        d.line((470, y + 34, 900, y + 34), fill=GREY, width=2)
        d.text((500, y - 22), value, font=hf, fill=blue)
        y += 100
    notice(d, w, h)
    return im


def fold_and_tilt(im, rng):
    """A receipt folded in the middle, on a table, photographed from an angle."""
    w, h = im.size
    pad = 90
    table = Image.new("RGB", (w + 2 * pad, h + 2 * pad), (96, 86, 74))
    table.paste(im, (pad, pad))
    d = ImageDraw.Draw(table, "RGBA")
    mid = pad + h // 2
    for k in range(40):  # the crease: a soft shadow under the fold
        d.line((pad, mid + k, pad + w, mid + k), fill=(0, 0, 0, max(0, 70 - 2 * k)))
    tw, th = table.size
    quad = (int(tw * 0.10), 0, 0, th, tw, th, int(tw * 0.86), int(th * 0.04))  # upper left, lower left, ...
    shot = table.transform((tw, th), Image.QUAD, quad, resample=Image.BICUBIC)
    return photo(shot, rng, 1.5)


def dim(im, brightness=0.62, contrast=0.75):
    return ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(brightness)).enhance(contrast)


def check_receipt(data):
    """The receipt's own arithmetic: line totals, subtotal, discounts, total and change all add up."""
    num = lambda s: float(s.replace(".", "").replace(",", "."))
    items = data["items"]
    for desc, qty, _, price, total, *_ in items:
        assert round(num(qty) * num(price) + 1e-9, 2) == num(total), desc
    assert round(sum(num(i[4]) for i in items), 2) == num(data["subtotal"])
    if "discounts" in data:
        assert round(sum(num(i[5]) for i in items if i[5]), 2) == num(data["discounts"])
        assert round(num(data["subtotal"]) - num(data["discounts"]), 2) == num(data["total"])
        paid = sum(num(v) for _, v in data["payments"])
        assert round(paid - num(data["total"]), 2) == num(data["change"])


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
    for name in ("receipt-2-photo", "receipt-3-photo", "receipt-4", "receipt-5-perspective"):
        check_receipt(DOCS[name])
    images = {
        "body-composition-1": body_composition(DOCS["body-composition-1"]),
        "body-composition-2": body_composition_compare(DOCS["body-composition-2"]),
        "blood-panel-1": blood_panel(DOCS["blood-panel-1"]),
        "prescription-3-handwritten": handwritten_prescription(DOCS["prescription-3-handwritten"]),
        "meal-plan-1": meal_plan(DOCS["meal-plan-1"]),
        "meal-plan-2": meal_plan_week(DOCS["meal-plan-2"]),
    }
    images["blood-panel-1-photo"] = photo(images["blood-panel-1"], rng, 3.0)
    images["receipt-2-photo"] = photo(receipt(DOCS["receipt-2-photo"]), rng, -4.0)
    images["blood-panel-2-photo"] = photo(blood_panel_compare(DOCS["blood-panel-2-photo"]), rng, -2.5)
    images["receipt-3-photo"] = photo(thermal_receipt(DOCS["receipt-3-photo"]), rng, 2.5)
    images["body-composition-3"] = body_composition_segments(DOCS["body-composition-3"])
    images["blood-panel-3"] = blood_count_full(DOCS["blood-panel-3"])
    images["prescription-4"] = prescription(DOCS["prescription-4"])[0]
    images["receipt-4"] = receipt(DOCS["receipt-4"], w=760)
    rx5, where = prescription(DOCS["prescription-5-stamp-photo"])
    images["prescription-5-stamp-photo"] = photo(stamp(rx5, (330, where[0] + 30)), rng, -3.0)
    images["body-composition-4-printout-photo"] = photo(scale_printout(DOCS["body-composition-4-printout-photo"]),
                                                        rng, 5.0)
    images["blood-panel-4-lowres"] = low_resolution(blood_panel(DOCS["blood-panel-4-lowres"]))
    images["meal-plan-3-handwritten"] = photo(handwritten_meal_plan(DOCS["meal-plan-3-handwritten"]), rng, 2.0)
    images["body-composition-5-handwritten-form"] = photo(
        handwritten_form(DOCS["body-composition-5-handwritten-form"]), rng, -2.0)
    images["receipt-5-perspective"] = fold_and_tilt(receipt(DOCS["receipt-5-perspective"]), rng)
    images["prescription-6-cursive-photo"] = dim(photo(handwritten_prescription(
        DOCS["prescription-6-cursive-photo"]), rng, -3.5))
    written = []
    for name, im in sorted(images.items()):
        path = out_dir / f"{name}.png"
        fit(im).save(path, optimize=True)
        written.append(path)
    return written


if __name__ == "__main__":
    for p in main(*sys.argv[1:]):
        print(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p)
