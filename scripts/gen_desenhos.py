"""
Gera os desenhos dos componentes em public/assets/componentes/<id>.svg.

São ilustrações próprias (sem direitos de terceiros), em 320 x 220. As proporções são
aproximadas: servem para reconhecer a peça, não para conferir pinagem nem medidas.

Uso:
    python scripts/gen_desenhos.py
"""
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "public" / "assets" / "componentes"
OURO, PRETO, METAL = "#e3b341", "#20262c", "url(#metal)"
DEFS = """<defs>
<linearGradient id="metal" x2="0" y2="1"><stop offset="0" stop-color="#f4f6f8"/><stop offset=".5" stop-color="#b9c2ca"/><stop offset="1" stop-color="#8b969f"/></linearGradient>
<linearGradient id="metalh"><stop offset="0" stop-color="#8b969f"/><stop offset=".35" stop-color="#f4f6f8"/><stop offset="1" stop-color="#8b969f"/></linearGradient>
<linearGradient id="verde"><stop offset="0" stop-color="#1d7a55"/><stop offset=".35" stop-color="#4fc592"/><stop offset="1" stop-color="#17664a"/></linearGradient>
<linearGradient id="escuro"><stop offset="0" stop-color="#15191d"/><stop offset=".35" stop-color="#5a646e"/><stop offset="1" stop-color="#15191d"/></linearGradient>
<linearGradient id="azul"><stop offset="0" stop-color="#14315c"/><stop offset=".35" stop-color="#4a7fc4"/><stop offset="1" stop-color="#122b50"/></linearGradient>
<radialGradient id="lente" cx=".38" cy=".35"><stop offset="0" stop-color="#8fb6e8"/><stop offset=".35" stop-color="#2b4a78"/><stop offset="1" stop-color="#0a0f16"/></radialGradient>
</defs>"""


# ---------- formas básicas ----------
def R(x, y, w, h, f, r=0, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" {extra}/>'


def C(x, y, r, f, extra=""):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" {extra}/>'


def E(x, y, rx, ry, f, extra=""):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{f}" {extra}/>'


def P(d, f="none", s="none", w=0, extra=""):
    return f'<path d="{d}" fill="{f}" stroke="{s}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'


def T(x, y, t, size=9, f="#fff", anchor="middle", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="Arial,Helvetica,sans-serif" font-size="{size}" font-weight="700" '
            f'fill="{f}" text-anchor="{anchor}" {extra}>{t}</text>')


def G(t, *partes):
    return f'<g transform="{t}">{"".join(partes)}</g>'


# ---------- peças que se repetem ----------
def placa(x, y, w, h, cor, furos=10, r=6):
    """Placa de circuito com espessura e um furo em cada canto (furos = distância à borda; 0 = sem furo)."""
    s = R(x, y + 5, w, h, "#0b1a24", r, 'opacity=".35"') + R(x, y, w, h, cor, r, 'stroke="#000" stroke-opacity=".25"')
    if furos:
        for cx in (x + furos, x + w - furos):
            for cy in (y + furos, y + h - furos):
                s += C(cx, cy, 4.6, OURO) + C(cx, cy, 3, "#e9eff4")
    return s


def pinos(x, y, n, passo=11, vertical=False, corpo=PRETO):
    c = n * passo
    s = R(x, y, passo if vertical else c, c if vertical else passo, corpo, 1.5)
    for i in range(n):
        px, py = (x, y + i * passo) if vertical else (x + i * passo, y)
        s += R(px + passo * .3, py + passo * .3, passo * .4, passo * .4, OURO)
    return s


def ilhas(x, y, n, passo=12, vertical=False, r=3.6):
    return "".join(C(x + (0 if vertical else i * passo), y + (i * passo if vertical else 0), r, OURO)
                   + C(x + (0 if vertical else i * passo), y + (i * passo if vertical else 0), r * .45, "#26323b")
                   for i in range(n))


def chip(x, y, w, h, texto="", n=0, tam=7, lados="tb"):
    s = ""
    for i in range(n):
        if "t" in lados:
            px = x + (i + .5) * w / n - 1.3
            s += R(px, y - 4, 2.6, h + 8, "#c9d0d6")
        if "l" in lados:
            py = y + (i + .5) * h / n - 1.3
            s += R(x - 4, py, w + 8, 2.6, "#c9d0d6")
    s += R(x, y, w, h, PRETO, 2) + C(x + 5, y + 5, 1.5, "#66727d")
    return s + (T(x + w / 2, y + h / 2 + tam * .36, texto, tam, "#cfd7de") if texto else "")


def smd(x, y, w=8, h=4, cor="#b98b5e"):
    return R(x, y, w, h, "#d5dbe0", .6) + (R(x + 2, y, w - 4, h, cor) if w >= h else R(x, y + 2, w, h - 4, cor))


def borne(x, y, n, passo=20, cor="#2f8f5b", h=24):
    s = R(x, y, n * passo, h, cor, 2, 'stroke="#000" stroke-opacity=".3"')
    for i in range(n):
        cx = x + (i + .5) * passo
        s += C(cx, y + h / 2, 6, METAL) + P(f"M{cx - 4} {y + h / 2}h8", s="#56616b", w=1.8)
    return s


def usbc(x, y, w=34, h=22):
    return R(x, y, w, h, METAL, 5, 'stroke="#75808a"') + R(x + 6, y + h - 7, w - 12, 4, "#46505a", 2)


def parafuso(diam, comp, rotulo):
    """Parafuso de cabeça cilíndrica com Allen, na mesma escala (13 px por mm) para todos."""
    k = 13
    d, c, dk, hk = diam * k, comp * k, diam * 1.85 * k, diam * k
    x0, cy = 160 - (c + hk) / 2 - 22, 92
    s = R(x0, cy - dk / 2, hk, dk, METAL, 4, 'stroke="#6d7882"')
    s += "".join(P(f"M{x0 + 4 + i * 5} {cy - dk / 2 + 3}v{dk - 6}", s="#7f8a94", w=1) for i in range(int((hk - 6) / 5)))
    x1 = x0 + hk
    s += P(f"M{x1} {cy - d / 2}h{c - 4}l4 4v{d - 8}l-4 4h-{c - 4}z", METAL, "#6d7882", 1)
    s += "".join(P(f"M{x1 + 5 + i * 6} {cy - d / 2}l3 {d}", s="#727d87", w=1.6) for i in range(int((c - 10) / 6)))
    hx, r = x1 + c + 44, dk / 2
    s += C(hx, cy, r, METAL, 'stroke="#6d7882"')
    a = r * .5
    s += P(f"M{hx + a} {cy}l{-a / 2} {a * .87}h{-a}l{-a / 2} {-a * .87}l{a / 2} {-a * .87}h{a}z", "#2b343c")
    y = cy + dk / 2 + 20
    s += P(f"M{x1} {y - 6}v12M{x1 + c} {y - 6}v12M{x1} {y}h{c}", s="#51606c", w=1.5)
    s += T(x1 + c / 2, y + 20, f"{comp} mm", 14, "#33424e") + T(160, 206, rotulo, 17, "#0e2433")
    return s


D = {}

# ---------- Energia ----------
D["celula-18650"] = "".join(
    G(f"translate({x} 0)", R(-26, 42, 52, 146, "url(#verde)", 6), E(0, 188, 26, 7, "#17664a"),
      R(-26, 38, 52, 8, "#e8edf0", 3), E(0, 38, 26, 7, "#f5f7f8", 'stroke="#aab4bc"'), E(0, 35, 12, 4, "#c3ccd3"),
      R(-12, 27, 24, 8, "url(#metalh)"), E(0, 27, 12, 3.6, "#f1f4f6", 'stroke="#9aa5ae"'),
      T(0, 0, "18650  Li-ion", 13, "#fff", extra='transform="translate(5 118) rotate(-90)"'), T(0, 64, "+", 18))
    for x in (92, 160, 228))
D["placa-bms-3s-20-a"] = (
    placa(40, 56, 240, 108, "#1c4f8c", 0)
    + "".join(chip(60 + i * 34, 72, 26, 22, "", 4) for i in range(6))
    + chip(140, 114, 44, 18, "3S BMS", 7, 7) + "".join(smd(66 + i * 15, 108, 10, 6, "#30373d") for i in range(4))
    + "".join(smd(66 + i * 15, 122, 10, 6, "#30373d") for i in range(4)) + "".join(smd(200 + i * 14, 112, 9, 5) for i in range(5))
    + "".join(R(x, 140, 30, 20, "url(#metal)", 3) + T(x + 15, 154, t, 9, "#1d2a34")
              for x, t in ((50, "B-"), (88, "B1"), (126, "B2"), (164, "B+"), (202, "P+"), (240, "P-")))
    + T(160, 192, "3S · 20 A · 12,6 V", 15, "#0e2433"))
D["carregador-usb-c-pd-ip2369"] = (
    placa(58, 46, 204, 122, "#17212b") + usbc(143, 34, 38, 26) + chip(84, 80, 38, 38, "IP2369", 7, 8, "tl")
    + R(138, 76, 58, 54, "#4a525a", 5) + R(143, 81, 48, 44, "#5f6972", 4) + T(167, 108, "100", 13, "#d9dfe4")
    + "".join(smd(208, 78 + i * 12, 14, 7) for i in range(4)) + "".join(smd(84 + i * 13, 130, 9, 5, "#30373d") for i in range(4))
    + borne(168, 142, 2, 22) + T(196, 184, "BAT", 11, "#0e2433") + C(236, 80, 3, "#53e08a") + C(236, 92, 3, "#53e08a")
    + T(108, 184, "USB-C PD · 45 W", 12, "#0e2433"))
D["suporte-para-3-18650"] = (
    P("M44 60C20 60 26 26 58 22", s="#d23b34", w=5) + P("M276 156c26 0 22 36-12 40", s="#20262c", w=5)
    + R(40, 42, 240, 136, "#1b2025", 8) + "".join(
        R(52, 52 + i * 41, 216, 34, "#343c44", 4) + E(160, 69 + i * 41, 92, 13, "#434d56")
        + P("M58 {0}l6 -9 5 18 5 -18 5 18 5 -18 4 9".format(69 + i * 41), s="#cfd6dc", w=2.4)
        + R(256, 60 + i * 41, 6, 18, "#cfd6dc", 1) + T(100, 74 + i * 41, "–", 15, "#e9eff4") + T(242, 74 + i * 41, "+", 15, "#e9eff4")
        + T(170, 73 + i * 41, "18650", 11, "#8c98a3") for i in range(3)))
D["regulador-5-v-pololu-d36v50f5"] = (
    placa(80, 40, 160, 140, "#14593e", 12) + R(112, 62, 72, 72, "#3d454d", 6) + R(118, 68, 60, 60, "#565f68", 5)
    + T(148, 104, "4R7", 15, "#d9dfe4") + chip(196, 66, 26, 26, "", 5, lados="tl") + "".join(smd(194, 104 + i * 13, 16, 8) for i in range(3))
    + "".join(smd(94, 74 + i * 14, 12, 7) for i in range(4)) + ilhas(100, 154, 8, 17, r=5)
    + T(160, 204, "D36V50F5 · saída 5 V", 14, "#0e2433"))
D["modulo-ina219"] = (
    placa(84, 34, 152, 146, "#5b2f86", 13) + borne(132, 40, 2, 28, "#2465b0", 28) + T(146, 82, "Vin+", 8) + T(174, 82, "Vin–", 8)
    + R(134, 90, 52, 24, "#c9d0d6", 2) + R(143, 90, 34, 24, PRETO) + T(160, 106, "R100", 10) + chip(146, 128, 28, 16, "INA219", 4, 6)
    + smd(108, 100, 12, 6) + smd(108, 114, 12, 6, "#30373d") + smd(200, 100, 12, 6) + smd(200, 114, 12, 6, "#30373d")
    + pinos(127, 164, 6) + "".join(T(132.5 + i * 11, 160, t, 5) for i, t in enumerate(("VCC", "GND", "SCL", "SDA", "V–", "V+")))
    + T(160, 206, "INA219 · I²C", 14, "#0e2433"))
D["porta-fusivel-de-lamina-fusivel-10-a"] = (
    P("M20 110C46 80 62 132 92 110", s="#d23b34", w=9) + P("M160 110c22-18 26 12 44 0", s="#d23b34", w=9)
    + R(84, 82, 84, 56, "#20262c", 9) + R(92, 72, 68, 28, "#343c44", 7) + R(100, 78, 52, 6, "#4d5761", 3)
    + T(126, 122, "12 V", 12, "#c4ced6")
    + R(222, 104, 14, 66, METAL, 2, 'stroke="#75808a"') + R(258, 104, 14, 66, METAL, 2, 'stroke="#75808a"')
    + P("M212 58q0-8 8-8h54q8 0 8 8v40q0 8-8 8h-54q-8 0-8-8z", "#d8322b", "#9d1f1a", 1.5)
    + P("M229 104V84q18-22 36 0v20", s="#f3b7b3", w=4) + T(247, 71, "10", 17) + T(247, 196, "fusível 10 A", 12, "#0e2433"))
D["chave-liga-desliga-10-a"] = (
    C(106, 104, 66, "#14181c") + C(106, 104, 60, "#2f373e") + C(106, 104, 47, "#14181c")
    + P("M106 60a44 44 0 0 1 0 88a44 44 0 0 1 0-88z", "#3b444d") + P("M62 104a44 44 0 0 1 88 0z", "#59646e")
    + P("M106 72v20", s="#fff", w=5) + C(106, 126, 9, "none", 'stroke="#fff" stroke-width="4.5"')
    + R(204, 48, 14, 112, "#2f373e", 5) + R(218, 64, 46, 80, "#1b2025", 3) + P("M204 78q-14 26 0 52z", "#59646e")
    + "".join(P(f"M{x} 70v68", s="#46515b", w=3) for x in (226, 233, 240))
    + R(264, 78, 32, 13, METAL, 2) + C(286, 84.5, 3, "#5b6670") + R(264, 116, 32, 13, METAL, 2) + C(286, 122.5, 3, "#5b6670")
    + T(106, 200, "frente", 12, "#51606c") + T(240, 200, "lado", 12, "#51606c"))


def xt30(macho):
    s = P("M-40-26h66l14 14v24l-14 14h-66z", "#f2b51d", "#b27f08", 2) + R(-52, -20, 14, 40, "#d99c0f", 2)
    s += P("M-32-16h50M-32 16h50", s="#d99c0f", w=3)
    if macho:
        s += R(40, -15, 26, 9, OURO, 3, 'stroke="#9a731a"') + R(40, 6, 26, 9, OURO, 3, 'stroke="#9a731a"')
    else:
        s += C(33, -9, 5, "#5d4306") + C(33, 10, 5, "#5d4306")
    return s + T(-8, 5, "XT30", 14, "#6d4b02")


D["conector-xt30-par"] = (
    P("M14 58h52M264 134h44", s="#d23b34", w=9) + P("M14 84h52M264 160h44", s="#20262c", w=9)
    + G("translate(112 71)", xt30(True)) + G("translate(214 147) scale(-1 1)", xt30(False).split("<text")[0])
    + T(222, 152, "XT30", 14, "#6d4b02") + T(112, 122, "macho", 12, "#51606c") + T(214, 200, "fêmea", 12, "#51606c"))
D["fio-de-silicone-18-awg-metros"] = "".join(
    G(f"translate({x} 98)", *[E(0, i * 5, 54 - i, 40 - i, "none", f'stroke="{c2 if i % 2 else c}" stroke-width="7"') for i in range(4)],
      P("M50 24c20 20-4 46 24 62", s=c, w=7), P("M74 86l9 9", s="#d08b4f", w=5))
    for x, c, c2 in ((88, "#d8322b", "#b3231d"), (212, "#2a3138", "#14181c"))) + T(136, 208, "18 AWG · 0,8 mm²", 14, "#0e2433")
D["capacitor-eletrolitico-1000-uf-25-v"] = (
    P("M142 160v48M178 160v34", s="#aab4bc", w=4) + R(112, 34, 96, 130, "url(#azul)", 7) + E(160, 164, 48, 9, "#0f2443")
    + R(180, 42, 20, 122, "#c9d6e6", 0, 'opacity=".9"') + "".join(R(186, 58 + i * 28, 8, 3, "#14315c") for i in range(4))
    + E(160, 36, 48, 11, "#d5dce2", 'stroke="#7d8892"') + P("M160 36l-26-5M160 36l28-4M160 36v10", s="#8a959e", w=2)
    + T(146, 98, "1000 µF", 14) + T(146, 118, "25 V", 14) + T(122, 206, "+", 18, "#0e2433") + T(198, 192, "–", 18, "#0e2433"))

# ---------- Movimento ----------
D["motor-jga25-370-com-encoder"] = (
    "".join(P(f"M46 {84 + i * 9}C10 {84 + i * 9} 22 {168 + i * 5} 62 {172 + i * 5}", s=c, w=3.4)
            for i, c in enumerate(("#d23b34", "#20262c", "#e3b341", "#3aa269", "#2f74c0", "#e9e9e9")))
    + R(44, 62, 8, 90, "#1f6b46", 2) + R(52, 80, 14, 54, "#20262c", 3) + R(66, 68, 92, 78, METAL, 6, 'stroke="#6d7882"')
    + P("M66 88h92M66 126h92", s="#9aa5ae", w=1.5) + R(158, 60, 74, 94, METAL, 4, 'stroke="#6d7882"')
    + P("M182 60v94M208 60v94", s="#7d8892", w=2) + R(232, 92, 10, 30, "#d2b266", 2) + R(242, 101, 52, 12, METAL, 2, 'stroke="#6d7882"')
    + P("M254 104h36", s="#dfe5ea", w=2) + T(112, 111, "JGA25-370", 12, "#33424e") + T(195, 175, "redução", 11, "#51606c")
    + T(48, 50, "encoder", 11, "#51606c") + T(268, 134, "eixo 4 mm", 11, "#51606c"))
D["roda-65-mm-com-acoplador-4-mm"] = (
    "".join(R(122 - 6, 16, 12, 176, "#14181c", 3, f'transform="rotate({i * 15} 122 104)"') for i in range(12))
    + C(122, 104, 82, "#20262c") + C(122, 104, 60, "#f2b51d") + C(122, 104, 52, "#dca012")
    + "".join(P("M112 98L108 56h28l-4 42z", "#f7c742", "#b27f08", 1, f'transform="rotate({i * 72} 122 104)"') for i in range(5))
    + C(122, 104, 18, METAL, 'stroke="#6d7882"') + C(122, 104, 6, "#2b343c")
    + R(236, 72, 40, 34, "#d2a74a", 3, 'stroke="#8f6c1f"') + P("M243 72v34M269 72v34", s="#b58a30", w=2) + C(256, 89, 5, "#5d4306")
    + R(244, 106, 24, 26, "#c49a40", 2, 'stroke="#8f6c1f"') + T(256, 152, "acoplador", 11, "#51606c") + T(256, 166, "4 mm", 11, "#51606c")
    + T(122, 212, "Ø 65 mm", 13, "#0e2433"))
D["driver-tb6612fng"] = (
    placa(92, 28, 136, 152, "#b3262c", 0) + ilhas(104, 45, 8, 17, True, 5) + ilhas(216, 45, 8, 17, True, 5)
    + "".join(T(114, 48 + i * 17, t, 7, anchor="start") + T(206, 48 + i * 17, u, 7, anchor="end")
              for i, (t, u) in enumerate(zip(("VM", "VCC", "GND", "AO1", "AO2", "BO2", "BO1", "GND"),
                                             ("PWMA", "AIN2", "AIN1", "STBY", "BIN1", "BIN2", "PWMB", "GND"))))
    + chip(142, 78, 36, 48, "", 11, lados="l")
    + T(0, 0, "TB6612", 9, "#cfd7de", extra='transform="translate(163 102) rotate(-90)"')
    + smd(146, 46, 26, 14, "#e0a63a") + smd(148, 146, 10, 6) + smd(164, 146, 10, 6) + T(160, 206, "TB6612FNG", 15, "#0e2433"))

# ---------- Controle ----------
D["esp32-devkit-v1-wroom-32"] = (
    placa(36, 50, 248, 112, "#1a2026", 0, 5) + pinos(62, 54, 15, 13) + pinos(62, 145, 15, 13)
    + R(170, 74, 92, 64, METAL, 3, 'stroke="#7d8892"') + T(214, 104, "ESP-WROOM-32", 9.5, "#33424e") + T(214, 118, "Wi-Fi + BT", 8, "#51606c")
    + P("M268 78h10v9h-10v9h10v9h-10v9h10v9h-10v9h10", s=OURO, w=2.4) + chip(108, 90, 30, 30, "CP2102", 6, 6, "tl")
    + R(26, 90, 32, 32, METAL, 3, 'stroke="#75808a"') + R(30, 100, 6, 12, "#46505a") + smd(148, 82, 10, 6) + smd(148, 94, 10, 6)
    + "".join(R(66, y, 18, 14, "#cfd6dc", 2) + C(75, y + 7, 4, "#20262c") for y in (74, 124)) + T(92, 84, "EN", 7) + T(98, 134, "BOOT", 7)
    + C(152, 120, 3, "#ff5c52") + T(160, 194, "ESP32 DevKit V1", 15, "#0e2433"))
D["imu-bno085"] = (
    placa(86, 58, 118, 118, "#253f8f", 13) + chip(126, 92, 38, 30, "BNO085", 6, 7, "tl") + smd(112, 98, 6, 12) + smd(176, 98, 6, 12)
    + pinos(107, 156, 7)
    + G("translate(236 124)", P("M0 0L48 22M40 12l8 10-13 1", s="#d23b34", w=3.5), P("M0 0V-62M-7-51L0-62l7 11", s="#2f74c0", w=3.5),
        P("M0 0L46-26M33-26h13l-7 11", s="#2c9a5f", w=3.5), C(0, 0, 4, "#20262c"),
        T(58, 32, "x", 14, "#d23b34"), T(56, -28, "y", 14, "#2c9a5f"), T(14, -58, "z", 14, "#2f74c0"))
    + T(145, 204, "IMU de 9 eixos · I²C", 14, "#0e2433"))
D["oled-ssd1306-0-96"] = (
    placa(74, 24, 172, 158, "#1d4f94", 12) + pinos(138, 28, 4) + "".join(T(143.5 + i * 11, 48, t, 5) for i, t in enumerate(("GND", "VCC", "SCL", "SDA")))
    + R(80, 54, 160, 98, "#0a0e12", 3) + R(88, 62, 144, 78, "#05080b", 2) + T(96, 82, "ROVER", 17, "#6fe3ff", "start")
    + T(96, 102, "Bat 11,8 V", 12, "#6fe3ff", "start") + T(96, 120, "IP 10.0.0.7", 12, "#6fe3ff", "start")
    + R(200, 70, 24, 12, "none", 2, 'stroke="#6fe3ff" stroke-width="2"') + R(203, 73, 14, 6, "#6fe3ff") + R(224, 73, 3, 6, "#6fe3ff")
    + P("M128 152h64l-8 16h-48z", "#a3672f") + T(160, 206, "0,96&quot; · 128 × 64", 14, "#0e2433"))
D["placa-perfurada-ou-mini-protoboard"] = (
    placa(24, 30, 146, 156, "#2c8a4f", 9)
    + "".join(C(45 + i * 11.6, 46 + j * 11.4, 3.4, "#d9b35a") + C(45 + i * 11.6, 46 + j * 11.4, 1.5, "#173d26") for i in range(10) for j in range(12))
    + R(194, 48, 104, 124, "#cfd8df", 5) + R(194, 44, 104, 124, "#fafbfc", 5, 'stroke="#b4bfc7"') + R(241, 44, 10, 124, "#dbe2e7")
    + "".join(R(202 + (i + (i > 3) * .75) * 10.2, 54 + j * 10.6, 4.4, 4.4, "#4b5761", 1) for i in range(8) for j in range(11))
    + T(97, 206, "perfurada", 12, "#51606c") + T(246, 192, "protoboard", 12, "#51606c"))
D["kit-de-jumpers-dupont"] = "".join(
    P(f"M{54 + i * 24} 62C{54 + i * 24} {110 + i % 3 * 6} {44 + i * 26} {110 - i % 2 * 12} {44 + i * 26} 158", s=c, w=6)
    + R(48 + i * 24, 30, 12, 34, PRETO, 2) + (R(52.4 + i * 24, 12, 3.2, 18, OURO) if i % 3 != 2 else R(51 + i * 24, 32, 6, 5, OURO))
    + R(38 + i * 26, 156, 12, 34, PRETO, 2) + (R(42.4 + i * 26, 190, 3.2, 18, OURO) if i % 3 == 0 else R(41 + i * 26, 183, 6, 5, OURO))
    for i, c in enumerate(("#7a4a24", "#d23b34", "#ee7f22", "#f2c81d", "#3aa269", "#2f74c0", "#8650b5", "#8d99a4", "#f3f5f6", "#2b343c")))

# ---------- Computação ----------
D["raspberry-pi-5-8-gb"] = (
    placa(34, 34, 236, 152, "#1f7a4a", 10, 9) + pinos(58, 38, 20, 7.6) + pinos(58, 45.6, 20, 7.6)
    + R(118, 80, 46, 46, METAL, 3, 'stroke="#7d8892"') + T(141, 101, "BCM", 10, "#33424e") + T(141, 113, "2712", 10, "#33424e")
    + chip(174, 80, 30, 46, "8 GB", 0, 9) + chip(68, 78, 28, 28, "", 6, lados="tl") + chip(212, 104, 20, 20, "RP1")
    + R(234, 40, 54, 40, METAL, 2, 'stroke="#75808a"') + R(280, 46, 8, 28, "#2f3a44")
    + R(234, 88, 54, 40, METAL, 2, 'stroke="#75808a"') + R(280, 93, 8, 30, "#2b6fd0")
    + R(234, 136, 54, 40, METAL, 2, 'stroke="#75808a"') + R(280, 141, 8, 30, "#2f3a44")
    + usbc(50, 170, 30, 20) + R(94, 172, 24, 18, METAL, 2) + R(128, 172, 24, 18, METAL, 2)
    + R(170, 142, 9, 40, "#eef1f3", 1) + R(188, 142, 9, 40, "#eef1f3", 1) + T(92, 146, "Raspberry Pi 5", 10) + C(48, 74, 3, "#53e08a")
    + smd(74, 118, 12, 6) + smd(92, 118, 12, 6))
D["active-cooler-oficial-do-pi-5"] = (
    R(54, 46, 212, 134, "#8b969f", 8) + R(54, 40, 212, 134, "url(#metal)", 8, 'stroke="#75808a"')
    + "".join(R(66 + i * 11, 50, 5, 114, "#76818b", 2) for i in range(8)) + "".join(R(71 + i * 11, 50, 3, 114, "#f4f6f8", 1) for i in range(8))
    + R(160, 48, 98, 118, "#20262c", 8) + C(209, 104, 43, "#39434c") + C(209, 104, 39, "#14181c")
    + "".join(P("M209 104q-6-20 8-36q10 16 0 36z", "#4d5862", extra=f'transform="rotate({i * 32.7:.1f} 209 104)"') for i in range(11))
    + C(209, 104, 14, "#2b343c", 'stroke="#59646e"') + P("M252 162c26 6 14 28 34 30", s="#20262c", w=6) + R(282, 184, 16, 14, "#eef1f3", 2)
    + T(150, 206, "dissipador + ventoinha", 13, "#0e2433"))
D["cartao-microsd-64-gb-a2"] = (
    P("M108 26h74q8 0 8 8v26l20 20v14l-8 8v76q0 10-10 10H110q-10 0-10-10V34q0-8 8-8z", "#1b2025", "#000", 1)
    + P("M100 72h90l20 14v8l-8 8v18H100z", "#c2272d") + T(112, 60, "micro", 14, anchor="start") + T(157, 60, "SD", 18, anchor="start")
    + T(150, 106, "64 GB", 26) + T(150, 151, "A2", 22)
    + P("M112 168h78", s="#59646e", w=3) + T(150, 184, "microSDXC", 10, "#c4ced6"))

# ---------- Percepção ----------
D["rplidar-c1"] = (
    P("M48 126l112 38 112-38v34q0 8-8 11l-96 32q-8 3-16 0l-96-32q-8-3-8-11z", "#14181c")
    + P("M54 118l98-32q8-3 16 0l98 32q10 6 0 14l-98 34q-8 3-16 0l-98-34q-10-8 0-14z", "#343d45")
    + P("M96 62v56a64 22 0 0 0 128 0V62z", "url(#escuro)") + P("M96 78a64 22 0 0 0 128 0v26a64 22 0 0 1-128 0z", "#0b0f13")
    + P("M118 97a64 22 0 0 0 40 6", s="#c2342e", w=4, extra='opacity=".8"') + E(160, 62, 64, 22, "#4b555f", 'stroke="#6b7680"')
    + E(160, 61, 46, 15, "#414b54") + T(160, 66, "RPLIDAR C1", 11, "#dbe2e7")
    + P("M160 28a96 24 0 0 1 84 16M236 34l9 10-13 3", s="#fe8003", w=3.5) + P("M160 28a96 24 0 0 0-84 16", s="#fe8003", w=3.5, extra='stroke-dasharray="7 7"')
    + T(160, 20, "360°", 14, "#a85200"))
D["pi-camera-module-3-wide"] = (
    placa(92, 22, 136, 130, "#1d7a48", 13) + R(118, 40, 84, 78, "#20262c", 5) + C(160, 79, 35, "#39434c") + C(160, 79, 29, "#14181c")
    + C(160, 79, 24, "url(#lente)") + C(152, 71, 5, "#dcebff", 'opacity=".85"') + T(160, 132, "Camera Module 3 Wide", 8.5)
    + R(120, 138, 80, 16, "#f0f2f4", 2, 'stroke="#b4bfc7"') + R(124, 146, 72, 8, "#39434c") + P("M128 154h64v56h-64z", "#f7f8f9", "#b4bfc7", 1.5)
    + "".join(P(f"M{133 + i * 6} 156v52", s="#ccd4da", w=1.4) for i in range(10))
    + P("M84 79L36 36M84 79L36 122M36 36A84 84 0 0 0 36 122", s="#fe8003", w=3, extra='stroke-dasharray="6 6"') + T(34, 146, "120°", 14, "#a85200"))
D["flat-de-camera-do-pi-5-22-15-pinos"] = (
    P("M40 40h74c0 74 162 44 162 146h-84C192 116 40 142 40 40z", "#f7f8f9", "#aab4bc", 2)
    + "".join(P(f"M{47 + i * 5} 56C{47 + i * 5} {132 - i * 2} {198 + i * 5.6} {104 + i * 1.5} {198 + i * 5.6} 170", s="#c9d1d8", w=1.3) for i in range(13))
    + R(38, 26, 78, 20, "#2465b0", 2) + "".join(R(42 + i * 3.2, 28, 1.8, 13, OURO) for i in range(22))
    + R(190, 180, 88, 20, "#2465b0", 2) + "".join(R(195 + i * 5.3, 185, 2.8, 13, OURO) for i in range(15))
    + T(128, 41, "22 pinos · lado do Pi 5", 12, "#33424e", "start") + T(182, 195, "15 pinos · câmera", 12, "#33424e", "end"))
D["sensor-ultrassonico-hc-sr04"] = (
    placa(28, 44, 264, 112, "#1f62ad", 11)
    + "".join(C(x, 100, 47, METAL, 'stroke="#6d7882"') + C(x, 100, 40, "#8b969f") + C(x, 100, 37, "#2b343c")
              + "".join(P(f"M{x - 34} {100 + d}h68M{x + d} 66v68", s="#66727d", w=1.4) for d in range(-28, 29, 8)) + C(x, 100, 11, "#59646e")
              + C(x, 100, 40, "none", 'stroke="#aeb8c0" stroke-width="6"') for x in (88, 232))
    + R(143, 54, 34, 16, METAL, 8) + T(160, 90, "HC-SR04", 8) + T(41, 80, "T", 11) + T(279, 80, "R", 11)
    + "".join(R(140 + i * 12, 148, 4, 36, OURO) + T(0, 0, t, 7, extra=f'transform="translate({144.5 + i * 12} 144) rotate(-90)" ', anchor="start")
              for i, t in enumerate(("VCC", "TRIG", "ECHO", "GND"))) + R(136, 150, 48, 10, PRETO, 1)
    + T(160, 206, "VCC · TRIG · ECHO · GND", 12, "#0e2433"))

# ---------- Estrutura ----------
D["filamento-petg-kg"] = (
    C(140, 106, 88, "#2b343c") + C(140, 106, 80, "#3b464f") + C(140, 106, 70, "#fe8003")
    + "".join(C(140, 106, r, "none", 'stroke="#d86a00" stroke-width="1.6"') for r in range(36, 70, 5))
    + C(140, 106, 32, "#2b343c") + C(140, 106, 21, "#e9eff4")
    + "".join(P("M133 34h14l-3 34h-8z", "#2b343c", extra=f'transform="rotate({i * 60} 140 106)"') for i in range(6))
    + P("M206 128c40 24 20 56 68 60", s="#fe8003", w=5) + T(264, 80, "PETG", 20, "#0e2433") + T(264, 100, "1,75 mm", 13, "#51606c")
    + T(264, 118, "1 kg", 13, "#51606c"))
D["parafuso-m3-10"] = parafuso(3, 10, "M3 × 10")
D["parafuso-m3-6"] = parafuso(3, 6, "M3 × 6")
D["parafuso-m2-5-8"] = parafuso(2.5, 8, "M2,5 × 8")
D["parafuso-m2-6"] = parafuso(2, 6, "M2 × 6")
D["abracadeiras-de-nylon-pacote"] = (
    "".join(P(f"M46 {44 + i * 19}h206l20 5", s=c, w=8) + P(f"M80 {44 + i * 19}h166", s="#7d8892", w=2, extra='stroke-dasharray="1.5 4"')
            + R(30, 34 + i * 19, 22, 20, c, 4, 'stroke="#000" stroke-opacity=".25"') + R(37, 40 + i * 19, 8, 8, "#8b969f", 1)
            for i, c in enumerate(("#20262c", "#c3ccd3", "#20262c", "#c3ccd3")))
    + P("M118 166a36 30 0 1 1 60 6", s="#20262c", w=8) + R(106, 160, 24, 20, "#20262c", 4) + P("M172 176L214 196", s="#20262c", w=8))


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    for ident, corpo in D.items():
        usados = [d for d in DEFS.splitlines()[1:-1] if f'#{d.split(chr(34))[1]})' in corpo]
        defs = f"<defs>{''.join(usados)}</defs>" if usados else ""
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 220" width="640" height="440">{defs}{corpo}</svg>\n'
        (DESTINO / f"{ident}.svg").write_text(svg, encoding="utf8")
    print(f"{len(D)} desenhos gravados em {DESTINO}")


if __name__ == "__main__":
    main()
