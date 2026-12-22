"""
Gera content/componentes.json a partir da planilha lista_componentes.xlsx (aba "Compras").

O JSON alimenta a página "Lista de componentes" e o painel do visualizador 3D.
Usa só a biblioteca padrão do Python, então não precisa instalar nada.

Uso:
    python scripts/gen_componentes.py [--src lista_componentes.xlsx]

Imagens: cada item usa public/assets/componentes/<id>.svg (desenho). Para trocar por uma
foto, coloque <id>.webp, .jpg ou .png na mesma pasta e rode o script de novo.
"""
import argparse
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parent.parent
IMAGENS = ROOT / "public" / "assets" / "componentes"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

COLUNAS = {
    "Item": "nome",
    "Qtd": "qtd",
    "Preço unit.": "preco",
    "Status": "status",
    "Categoria": "categoria",
    "Especificação": "especificacao",
    "Loja / link": "link",
    "Observações": "observacoes",
}
LOJAS = {
    "mercadolivre.com.br": "Mercado Livre",
    "aliexpress.com": "AliExpress",
    "shopee.com.br": "Shopee",
    "eletrogate.com": "Eletrogate",
    "pololu.com": "Pololu",
    "casadarobotica.com": "Casa da Robótica",
    "marinostore.com": "Marinostore",
}
# Únicos parâmetros mantidos nos links; o resto é rastreamento de anúncio.
PARAMETROS_UTEIS = {"pdp_filters"}


def slug(texto):
    s = unicodedata.normalize("NFD", texto.replace("µ", "u"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"(?<=\d)[.,](?=\d)", "-", s)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def limpar_link(url):
    p = urlsplit(url)
    if p.scheme not in ("http", "https"):
        return None
    query = urlencode([(k, v) for k, v in parse_qsl(p.query) if k in PARAMETROS_UTEIS])
    return urlunsplit((p.scheme, p.netloc, p.path, query, ""))


def nome_da_loja(url):
    host = urlsplit(url).hostname or ""
    return next((nome for dominio, nome in LOJAS.items() if host.endswith(dominio)), host.removeprefix("www."))


def ler_aba(arquivo, aba):
    """Linhas da aba, como dicts {letra da coluna: texto}."""
    with zipfile.ZipFile(arquivo) as z:
        textos = []
        if "xl/sharedStrings.xml" in z.namelist():
            raiz = ET.fromstring(z.read("xl/sharedStrings.xml"))
            textos = ["".join(t.text or "" for t in si.iter(f"{NS}t")) for si in raiz.findall(f"{NS}si")]
        abas = {s.get("name"): s.get(REL) for s in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{NS}sheet")}
        if aba not in abas:
            sys.exit(f'Aba "{aba}" não encontrada. Abas: {", ".join(abas)}')
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        alvo = rels[abas[aba]].lstrip("/")
        folha = ET.fromstring(z.read(alvo if alvo.startswith("xl/") else f"xl/{alvo}"))

    linhas = []
    for row in folha.iter(f"{NS}row"):
        linha = {}
        for c in row.findall(f"{NS}c"):
            if c.get("t") == "inlineStr":
                valor = "".join(t.text or "" for t in c.iter(f"{NS}t"))
            else:
                v = c.find(f"{NS}v")
                valor = None if v is None else v.text
                if valor is not None and c.get("t") == "s":
                    valor = textos[int(valor)]
            if valor and valor.strip():
                linha[re.sub(r"\d", "", c.get("r"))] = valor.strip()
        linhas.append(linha)
    return linhas


def numero(texto):
    if texto is None:
        return None
    n = float(texto)
    return int(n) if n == int(n) else n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, default=ROOT / "lista_componentes.xlsx")
    ap.add_argument("--aba", default="Compras")
    args = ap.parse_args()

    linhas = ler_aba(args.src, args.aba)
    inicio = next((i for i, l in enumerate(linhas) if l.get("A") == "Item"), None)
    if inicio is None:
        sys.exit('Cabeçalho não encontrado: a coluna A precisa ter a célula "Item".')
    campos = {col: COLUNAS[t] for col, t in linhas[inicio].items() if t in COLUNAS}

    itens = []
    for linha in linhas[inicio + 1:]:
        d = {campo: linha.get(col) for col, campo in campos.items()}
        if not d.get("nome"):
            continue
        ident = slug(d["nome"])
        imagem = next((f"{ident}.{e}" for e in ("webp", "jpg", "png", "svg") if (IMAGENS / f"{ident}.{e}").exists()), None)
        if not imagem:
            print(f"aviso: sem imagem para {ident}", file=sys.stderr)
        link = limpar_link(d["link"]) if d.get("link") else None
        itens.append({
            "id": ident,
            "nome": d["nome"],
            "qtd": numero(d.get("qtd")) or 1,
            "preco": numero(d.get("preco")),
            "status": d.get("status") or "A comprar",
            "categoria": d.get("categoria") or "Outros",
            "especificacao": d.get("especificacao"),
            "link": link,
            "loja": nome_da_loja(link) if link else None,
            "observacoes": d.get("observacoes"),
            "imagem": imagem,
        })

    repetidos = {i["id"] for i in itens if sum(j["id"] == i["id"] for j in itens) > 1}
    if repetidos:
        sys.exit(f"Itens com o mesmo nome na planilha: {', '.join(sorted(repetidos))}")
    destino = ROOT / "content" / "componentes.json"
    destino.write_text(json.dumps(itens, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(itens)} componentes gravados em {destino.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
