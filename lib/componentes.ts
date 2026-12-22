/**
 * Componentes a comprar (content/componentes.json, gerado da planilha por
 * scripts/gen_componentes.py) e a ligação de cada um com as peças do modelo 3D.
 */
import dados from "@/content/componentes.json";
import { withBase } from "./site";

export type Componente = {
  id: string;
  nome: string;
  qtd: number;
  preco: number | null;
  status: string;
  categoria: string;
  especificacao: string | null;
  link: string | null;
  loja: string | null;
  observacoes: string | null;
  imagem: string | null;
};

export const componentes = dados as Componente[];
export const categorias = [...new Set(componentes.map((c) => c.categoria))];
export const buscarComponente = (id: string | null) => componentes.find((c) => c.id === id);

type No3D = {
  /** Peças do modelo que são o próprio componente. */
  pecas?: RegExp;
  /** Para o que não foi modelado: as peças onde ele é montado. */
  perto?: RegExp;
  /** Uma peça por unidade usada, para comparar a montagem com a lista. */
  conta?: RegExp;
  nota?: string;
};

/** Os nomes de peça são os dos nós dos arquivos .glb. As posições vêm das observações da planilha. */
const NO_3D: Record<string, No3D> = {
  "celula-18650": { pecas: /^celula_/, conta: /^celula_/ },
  "suporte-para-3-18650": {
    pecas: /^(caixa_pilhas|tampa_pilhas|contato_)/,
    nota: "No modelo, as células ficam em uma caixa impressa com contatos de mola e chapa.",
  },
  "carregador-usb-c-pd-ip2369": { perto: /^(parede_rear|chassi_monobloco)/ },
  "chave-liga-desliga-10-a": { perto: /^(parede_rear|chassi_monobloco)/ },
  "motor-jga25-370-com-encoder": { pecas: /^motor_/, conta: /^motor_/ },
  "roda-65-mm-com-acoplador-4-mm": { pecas: /^roda_/, conta: /^roda_/ },
  "driver-tb6612fng": { perto: /^placa_perfurada/ },
  "capacitor-eletrolitico-1000-uf-25-v": { perto: /^placa_perfurada/ },
  "esp32-devkit-v1-wroom-32": { perto: /^placa_perfurada/ },
  "imu-bno085": { perto: /^placa_perfurada/ },
  "placa-perfurada-ou-mini-protoboard": { pecas: /^placa_perfurada/ },
  "oled-ssd1306-0-96": {
    pecas: /^display_oled/,
    nota: "O modelo 3D usa um OLED de 2,42″ (SSD1309), maior que o da lista. O suporte impresso precisa ser ajustado, ou o item trocado.",
  },
  "raspberry-pi-5-8-gb": { pecas: /^raspberry_pi_5/, conta: /^raspberry_pi_5/ },
  "active-cooler-oficial-do-pi-5": { perto: /^raspberry_pi_5/ },
  "cartao-microsd-64-gb-a2": { perto: /^raspberry_pi_5/ },
  "rplidar-c1": { pecas: /^rplidar/, conta: /^rplidar/ },
  "pi-camera-module-3-wide": {
    pecas: /^sensor_cam_/,
    perto: /^pantilt_cabeca/,
    conta: /^(sensor_cam_|pantilt_cabeca)/,
  },
  "flat-de-camera-do-pi-5-22-15-pinos": { perto: /^(raspberry_pi_5|sensor_cam_|pantilt_cabeca)/ },
  "sensor-ultrassonico-hc-sr04": { pecas: /^sensor_hcsr04/, conta: /^sensor_hcsr04/ },
  "parafuso-m3-10": { perto: /^(base_|topo_|parede_|modulo_|chassi_|torre_|lidar_plataforma)/ },
  "parafuso-m3-6": { perto: /^(motor_|suporte_motor_)/ },
  "parafuso-m2-5-8": { perto: /^raspberry_pi_5/ },
  "parafuso-m2-6": { perto: /^(sensor_cam_|modulo_cam_|pantilt_cabeca)/ },
};

/** Comprados que aparecem em alguma montagem do modelo, mas não estão na planilha. */
const FORA_DA_LISTA = [
  { nome: "LiDAR TF-Luna", pecas: /^sensor_tfluna/ },
  { nome: "Servo SG90", pecas: /^servo_(pan|tilt)/ },
  { nome: "Servo MG996R", pecas: /^servo_direcao/ },
];

export type Local3D = { chaves: string[]; tipo: "peca" | "perto" | "nenhum"; nota?: string };

/** Peças da montagem aberta que correspondem ao componente. */
export function localizar(c: Componente, pecas: { chave: string; impressa: boolean }[]): Local3D {
  const no3d = NO_3D[c.id];
  const achar = (re?: RegExp) => (re ? pecas.filter((p) => re.test(p.chave)).map((p) => p.chave) : []);
  if (/^filamento/.test(c.id)) return { chaves: pecas.filter((p) => p.impressa).map((p) => p.chave), tipo: "peca" };
  const proprias = achar(no3d?.pecas);
  if (proprias.length) return { chaves: proprias, tipo: "peca", nota: no3d?.nota };
  const perto = achar(no3d?.perto);
  return { chaves: perto, tipo: perto.length ? "perto" : "nenhum", nota: no3d?.nota };
}

/** A posição do componente no robô é conhecida (modelado ou não)? */
export const temPosicao = (c: Componente) => Boolean(NO_3D[c.id]) || /^filamento/.test(c.id);

/** O componente tem peça própria em alguma das montagens? */
export const estaNoModelo = (c: Componente) => Boolean(NO_3D[c.id]?.pecas);

/** Componente da lista que corresponde a uma peça comprada do modelo. */
export const componenteDaPeca = (chave: string) => componentes.find((c) => NO_3D[c.id]?.pecas?.test(chave));

/** Diferenças entre o que a montagem usa e o que está na planilha. */
export function comparar(chaves: string[]): { faltam: string[]; sobram: string[] } {
  const contar = (re: RegExp) => chaves.filter((k) => re.test(k)).length;
  const faltam: string[] = [];
  const sobram: string[] = [];
  for (const f of FORA_DA_LISTA) {
    const n = contar(f.pecas);
    if (n) faltam.push(`${n} × ${f.nome}`);
  }
  for (const c of componentes) {
    const re = NO_3D[c.id]?.conta;
    if (!re) continue;
    const n = contar(re);
    if (n > c.qtd) faltam.push(`${n - c.qtd} × ${c.nome}`);
    else if (n < c.qtd) sobram.push(`${c.qtd - n} × ${c.nome}`);
  }
  return { faltam, sobram };
}

const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
export const reais = (n: number) => moeda.format(n);
export const subtotal = (c: Componente) => (c.preco === null ? null : c.preco * c.qtd);
export const imagemDe = (c: Componente) => (c.imagem ? withBase(`/assets/componentes/${c.imagem}`) : null);
export const classeStatus = (s: string) => (s === "Já tenho" ? "tenho" : s === "Comprado" ? "comprado" : "comprar");

/** Mesmas contas do topo da planilha, mais a quantidade de itens a comprar sem preço. */
export function totais(lista = componentes) {
  const soma = (l: Componente[]) => l.reduce((t, c) => t + (subtotal(c) ?? 0), 0);
  const aComprar = lista.filter((c) => classeStatus(c.status) === "comprar");
  return {
    total: soma(lista),
    gasto: soma(lista.filter((c) => c.status === "Comprado")),
    falta: soma(aComprar),
    aComprar: aComprar.length,
    semPreco: aComprar.filter((c) => c.preco === null).length,
  };
}
