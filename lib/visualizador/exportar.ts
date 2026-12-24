/** Baixa a lista de componentes em PDF ou planilha (.xlsx). Tudo é gerado no navegador. */
import { categorias, componentes, type Componente } from "@/lib/componentes";

export type Lista = {
  montagem: string;
  /** Diferenças entre a montagem aberta e a lista */
  faltam: string[];
  sobram: string[];
};

const TITULO = "Lista de componentes do Rover";
const ARQUIVO = "componentes-rover";
const COLUNAS = ["Categoria", "Componente", "Quantidade", "Especificação", "Observações"];
const porCategoria = () => categorias.flatMap((cat) => componentes.filter((c) => c.categoria === cat));
const linha = (c: Componente) => [c.categoria, c.nome, c.qtd, c.especificacao ?? "", c.observacoes ?? ""];

function notas(l: Lista): string[] {
  return [
    ...(l.faltam.length ? [`Esta montagem também usa: ${l.faltam.join(", ")}.`] : []),
    ...(l.sobram.length ? [`Esta montagem não usa: ${l.sobram.join(", ")}.`] : []),
  ];
}

function baixar(dados: BlobPart, tipo: string, extensao: string) {
  const url = URL.createObjectURL(new Blob([dados], { type: tipo }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `${ARQUIVO}.${extensao}`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

// ---------- PDF ----------

/** As fontes padrão do PDF não têm estes símbolos. */
const paraPdf = (t: string | number) => String(t).replace(/→/g, "para").replace(/(\d) kΩ/g, "$1 kohm").replace(/Ω/g, "ohm");

export async function baixarPdf(l: Lista) {
  const [{ jsPDF }, { autoTable }] = await Promise.all([import("jspdf"), import("jspdf-autotable")]);
  const pdf = new jsPDF({ format: "a4", unit: "mm" });
  const margem = 14;
  pdf.setProperties({ title: TITULO });
  pdf.setFont("helvetica", "bold").setFontSize(16).text(TITULO, margem, 18);
  pdf.setFont("helvetica", "normal").setFontSize(10).setTextColor(75, 99, 116);
  const texto = pdf.splitTextToSize([`Montagem: ${l.montagem}`, ...notas(l)].map(paraPdf).join("\n"), 210 - 2 * margem) as string[];
  pdf.text(texto, margem, 25);
  autoTable(pdf, {
    startY: 25 + texto.length * 4.6 + 2,
    margin: { left: margem, right: margem, bottom: 16 },
    head: [["Componente", "Qtd.", "Especificação", "Observações"]],
    body: categorias.flatMap((cat) => [
      [{ content: paraPdf(cat), colSpan: 4, styles: { fontStyle: "bold" as const, fillColor: [230, 238, 244] as [number, number, number] } }],
      ...componentes.filter((c) => c.categoria === cat).map((c) => linha(c).slice(1).map(paraPdf)),
    ]),
    styles: { font: "helvetica", fontSize: 9, cellPadding: 1.8, textColor: [14, 36, 51], lineColor: [216, 226, 233], lineWidth: 0.1, overflow: "linebreak" },
    headStyles: { fillColor: [7, 58, 89], textColor: 255 },
    columnStyles: { 0: { cellWidth: 52 }, 1: { cellWidth: 13, halign: "right" }, 2: { cellWidth: 57 } },
    theme: "grid",
    rowPageBreak: "avoid",
  });
  const paginas = pdf.getNumberOfPages();
  for (let i = 1; i <= paginas; i++) {
    pdf.setPage(i).setFontSize(8).setTextColor(111, 133, 147);
    pdf.text(`Projeto ROVER · página ${i} de ${paginas}`, margem, 297 - 8);
  }
  baixar(pdf.output("arraybuffer"), "application/pdf", "pdf");
}

// ---------- planilha ----------

const xml = (t: string) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

export async function baixarPlanilha(l: Lista) {
  const { strToU8, zipSync } = await import("fflate");
  // Estilos: 0 normal, 1 cabeçalho, 2 texto com quebra de linha, 3 título
  const celula = (v: string | number, coluna: number, n: number, estilo: number) => {
    const ref = `${"ABCDE"[coluna]}${n}`;
    return typeof v === "number"
      ? `<c r="${ref}" s="${estilo}"><v>${v}</v></c>`
      : v && `<c r="${ref}" s="${estilo}" t="inlineStr"><is><t xml:space="preserve">${xml(v)}</t></is></c>`;
  };
  const topo = [TITULO, `Montagem: ${l.montagem}`, ...notas(l)];
  const cabecalho = topo.length + 2;
  const itens = porCategoria().map(linha);
  const linhas = [
    ...topo.map((t, i) => `<row r="${i + 1}">${celula(t, 0, i + 1, i ? 0 : 3)}</row>`),
    `<row r="${cabecalho}">${COLUNAS.map((c, j) => celula(c, j, cabecalho, 1)).join("")}</row>`,
    ...itens.map((it, i) => `<row r="${cabecalho + 1 + i}">${it.map((v, j) => celula(v, j, cabecalho + 1 + i, 2)).join("")}</row>`),
  ];
  const tabela = `A${cabecalho}:E${cabecalho + itens.length}`;
  const inicio = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';
  const main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
  const rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
  const pacote = "http://schemas.openxmlformats.org/package/2006";
  const tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml";
  const partes: Record<string, string> = {
    "[Content_Types].xml": `<Types xmlns="${pacote}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="${tipo}.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="${tipo}.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="${tipo}.styles+xml"/></Types>`,
    "_rels/.rels": `<Relationships xmlns="${pacote}/relationships"><Relationship Id="rId1" Type="${rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
    "xl/workbook.xml": `<workbook xmlns="${main}" xmlns:r="${rel}"><sheets><sheet name="Componentes" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">Componentes!${tabela.replace(/([A-E])(\d+)/g, "$$$1$$$2")}</definedName><definedName name="_xlnm.Print_Titles" localSheetId="0">Componentes!$${cabecalho}:$${cabecalho}</definedName></definedNames></workbook>`,
    "xl/_rels/workbook.xml.rels": `<Relationships xmlns="${pacote}/relationships"><Relationship Id="rId1" Type="${rel}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="${rel}/styles" Target="styles.xml"/></Relationships>`,
    "xl/styles.xml": `<styleSheet xmlns="${main}"><fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><b/><sz val="14"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF073A59"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="4"><xf xfId="0"/><xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf><xf xfId="0" fontId="2" applyFont="1"/></cellXfs></styleSheet>`,
    "xl/worksheets/sheet1.xml": `<worksheet xmlns="${main}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView workbookViewId="0"><pane ySplit="${cabecalho}" topLeftCell="A${cabecalho + 1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${[14, 38, 12, 44, 52].map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join("")}</cols><sheetData>${linhas.join("")}</sheetData><autoFilter ref="${tabela}"/><pageSetup paperSize="9" orientation="landscape" fitToHeight="0"/></worksheet>`,
  };
  const zip = zipSync(Object.fromEntries(Object.entries(partes).map(([nome, t]) => [nome, strToU8(inicio + t)])));
  baixar(zip as Uint8Array<ArrayBuffer>, `${tipo}.sheet`, "xlsx");
}
