/** Nome, grupo e arquivo de cada peça do modelo, a partir do nome do nó no .glb. */
export type Montagem = { versao: "modular" | "slam"; tracao: "4x4" | "direcao"; mesa: "180" | "220" };

export const arquivoDoModelo = (m: Montagem) =>
  `${m.mesa === "220" ? "m220_" : ""}${m.versao}${m.tracao === "direcao" ? "_direcao" : ""}.glb`;

export type MetaPeca = { nome: string; grupo: string; impressa: boolean; arquivo?: string };

export const GRUPOS = [
  "Estrutura", "Movimento", "Direção", "Carcaça", "Bateria", "Eletrônica",
  "Display", "Sensores", "Pan-tilt", "Torre do LiDAR", "Outros",
];

const COMPRADA =
  /^(display_oled|motor_|roda_|servo_direcao|braco_original|celula_|contato_|placa_perfurada|raspberry_pi_5|sensor_|rplidar|servo_)/;
const LADO: Record<string, string> = { front: "frente", rear: "trás", left: "esquerda", right: "direita" };
const PAREDE: Record<string, string> = { front: "frontal", rear: "traseira", left: "esquerda", right: "direita" };
const MODULO: Record<string, string> = {
  hcsr04: "ultrassônico HC-SR04", tfluna: "LiDAR TF-Luna", cam: "câmera", tof: "ToF", blank: "tampa",
};
const genero = (s: string, f = "a") => (s === "esq" ? `esquerd${f}` : f === "a" ? "direita" : "direito");

type Regra = [RegExp, (m: RegExpMatchArray, mt: Montagem) => [nome: string, grupo: string, arquivo?: string]];

const REGRAS: Regra[] = [
  [/^suporte_display$/, (_, t) => ["Suporte do display", "Display", `so_${t.versao}/suporte_display_${t.versao}`]],
  [/^display_oled$/, () => ['Display OLED 2,42" (SSD1309)', "Display"]],
  [/^display_oled_tela$/, () => ["Tela do display", "Display"]],
  [/^chassi_monobloco$/, (_, t) => ["Chassi monobloco", "Estrutura", `mesa_220/pecas/chassi_monobloco_${t.tracao}`]],
  [/^topo_inteiro$/, (_, t) => ["Placa superior inteira", "Estrutura", `mesa_220/pecas/topo_${t.versao}_inteiro`]],
  [/^torre_lidar$/, () => ["Torre do LiDAR (peça única)", "Torre do LiDAR", "mesa_220/pecas/torre_lidar_inteira"]],
  [/^base_(frente|tras)/, (m, t) => [
    `Placa base (${m[1] === "tras" ? "trás" : "frente"})`, "Estrutura",
    t.tracao === "direcao" ? `so_direcao/${m.input}_direcao` : `comum/${m.input}`,
  ]],
  [/^topo_(frente|tras)/, (m) => [`Placa superior (${m[1] === "tras" ? "trás" : "frente"})`, "Estrutura", `topo_*_${m[1]}`]],
  [/^tala_topo$/, () => ["Tala da placa superior", "Estrutura", "tala_topo_*"]],
  [/^pilar_(\d)/, (m) => [`Pilar 45 mm ${m[1]}`, "Estrutura", "comum/pilar_45"]],
  [/^suporte_motor_(\d)/, (m) => [`Suporte do motor ${m[1]}`, "Movimento", "comum/suporte_motor"]],
  [/^motor_(\d)/, (m) => [`Motor JGA25-370 ${m[1]}`, "Movimento"]],
  [/^roda_(\d)/, (m) => [`Roda 65 mm ${m[1]}`, "Movimento"]],
  [/^roda_dianteira_(esq|dir)/, (m) => [`Roda dianteira (${genero(m[1])})`, "Direção"]],
  [/^semieixo_(esq|dir)/, (m) => [`Semieixo dianteiro (${genero(m[1], "o")})`, "Direção", `so_direcao/${m.input}`]],
  [/^manga_(esq|dir)/, (m) => [`Manga de eixo (${genero(m[1])})`, "Direção", `so_direcao/${m.input}`]],
  [/^barra_direcao$/, () => ["Barra de direção", "Direção", "so_direcao/barra_direcao"]],
  [/^braco_servo$/, () => ["Braço do servo de direção", "Direção", "so_direcao/braco_servo"]],
  [/^servo_direcao_mg996r$/, () => ["Servo de direção MG996R", "Direção"]],
  [/^braco_original_servo$/, () => ["Braço original do servo", "Direção"]],
  [/^parede_(front|rear|left|right)/, (m) => [`Parede ${PAREDE[m[1]]}`, "Carcaça", `comum/parede_${PAREDE[m[1]]}`]],
  [/^modulo_(\w+?)_(front|left|right)/, (m) => [`Módulo ${MODULO[m[1]] ?? m[1]} (${LADO[m[2]]})`, "Carcaça", `modulo_${m[1]}`]],
  [/^sensor_(\w+?)_(front|left|right)/, (m) => [`Sensor ${MODULO[m[1]] ?? m[1]} (${LADO[m[2]]})`, "Sensores"]],
  [/^caixa_pilhas$/, () => ["Caixa de pilhas 3×18650", "Bateria", "comum/caixa_pilhas"]],
  [/^tampa_pilhas$/, () => ["Tampa da caixa de pilhas", "Bateria", "comum/tampa_pilhas"]],
  [/^celula_18650_(\d)/, (m) => [`Célula 18650 ${m[1]}`, "Bateria"]],
  [/^contato_(\d)([ab])/, (m) => [`Contato ${m[2] === "a" ? "(mola)" : "(chapa)"} célula ${m[1]}`, "Bateria"]],
  [/^trilho_placa_(esq|dir)/, (m) => [`Trilho da placa (${genero(m[1])})`, "Eletrônica", `comum/${m.input}`]],
  [/^placa_perfurada$/, () => ["Placa perfurada 70×90", "Eletrônica"]],
  [/^raspberry_pi_5$/, () => ["Raspberry Pi 5", "Eletrônica"]],
  [/^pantilt_garfo$/, () => ["Garfo do pan-tilt", "Pan-tilt", "so_modular/pantilt_garfo"]],
  [/^pantilt_cabeca$/, () => ["Cabeça da câmera", "Pan-tilt", "so_modular/pantilt_cabeca"]],
  [/^pantilt_tampa$/, () => ["Tampa da cabeça", "Pan-tilt", "so_modular/pantilt_tampa"]],
  [/^servo_pan$/, () => ["Servo de pan (SG90)", "Pan-tilt"]],
  [/^servo_tilt$/, () => ["Servo de tilt (SG90)", "Pan-tilt"]],
  [/^lidar_coluna_(\d)/, (m) => [`Coluna da torre ${m[1]}`, "Torre do LiDAR", "so_slam/lidar_coluna_40"]],
  [/^lidar_plataforma$/, () => ["Plataforma do LiDAR", "Torre do LiDAR", "so_slam/lidar_plataforma"]],
  [/^rplidar_c1$/, () => ["RPLIDAR C1", "Torre do LiDAR"]],
];

export function metaPeca(chave: string, montagem: Montagem): MetaPeca {
  const impressa = !COMPRADA.test(chave);
  for (const [re, montar] of REGRAS) {
    const m = chave.match(re);
    if (!m) continue;
    const [nome, grupo, arquivo] = montar(m, montagem);
    return { nome, grupo, impressa, arquivo };
  }
  return { nome: chave, grupo: "Outros", impressa };
}
