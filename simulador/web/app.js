// Liga a página ao servidor do simulador.
import { Editor } from './editor.js';
import { COMPONENTES } from './rover3d.js';

const $ = id => document.getElementById(id);
const el = (nome, props = {}, ...filhos) => { const e = Object.assign(document.createElement(nome), props); e.append(...filhos); return e; };

// ---------- servidor ----------

class Erro extends Error { constructor(dados) { super(dados.erro); this.conflito = dados.conflito; } }

async function api(caminho, dados) {
  const r = await fetch('/api/' + caminho, dados === undefined ? {} :
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(dados) });
  const resposta = await r.json().catch(() => ({ erro: 'O simulador não respondeu. Confira o terminal em que ele foi aberto.' }));
  if (!r.ok) throw new Erro(resposta);
  return resposta;
}

let tempoAviso;
function avisar(texto) {
  $('aviso').textContent = texto;
  $('aviso').hidden = false;
  clearTimeout(tempoAviso);
  tempoAviso = setTimeout(() => { $('aviso').hidden = true; }, 5000);
}
const tentar = fn => async (...args) => {
  try { return await fn(...args); }
  catch (e) { avisar(e instanceof TypeError ? 'Sem conexão com o simulador. Ele foi fechado?' : e.message); }
};

function perguntar(texto, opcoes) {
  const d = $('pergunta');
  d.querySelector('p').textContent = texto;
  d.querySelector('form').replaceChildren(...opcoes.map(([valor, rotulo]) => el('button', { value: valor, textContent: rotulo })));
  d.returnValue = '';
  d.showModal();
  return new Promise(ok => d.addEventListener('close', () => ok(d.returnValue), { once: true }));
}

// ---------- arquivos ----------

const inicio = await api('inicio');
let aberto = null;              // { nome, versao, sujo }
const editor = new Editor(() => { if (aberto) { aberto.sujo = true; mostrarArquivo(); } });

function mostrarArquivo() {
  $('salvar').disabled = !aberto?.sujo;
  $('salvar').textContent = aberto?.sujo ? 'Salvar •' : 'Salvo';
  document.title = `${aberto?.sujo ? '• ' : ''}${aberto?.nome ?? 'Simulador'} – RoverSim`;
}

function listarArquivos(lista, atual) {
  $('arquivo').replaceChildren(...lista.map(n => el('option', { value: n, textContent: n })));
  $('arquivo').value = atual ?? '';
}

async function abrirArquivo(nome) {
  const a = await api('arquivo?nome=' + encodeURIComponent(nome));
  aberto = { nome, versao: a.versao, sujo: false };
  editor.abrir(a.texto, nome.endsWith('.py'));
  $('arquivo').value = nome;
  mostrarArquivo();
}

async function salvar() {
  if (!aberto?.sujo) return true;
  const nome = aberto.nome, texto = editor.texto;
  const gravar = versao => api('salvar', { nome, texto, versao });
  let r;
  try { r = await gravar(aberto.versao); }
  catch (e) {
    if (!e.conflito) throw e;
    const escolha = await perguntar(`"${nome}" foi alterado fora do simulador depois de aberto aqui. Qual versão manter?`,
      [['minha', 'A desta página'], ['disco', 'A do disco'], ['', 'Cancelar']]);
    if (escolha === 'disco') { await abrirArquivo(nome); return true; }
    if (escolha !== 'minha') return false;
    r = await gravar((await api('arquivo?nome=' + encodeURIComponent(nome))).versao);
  }
  aberto.versao = r.versao;
  aberto.sujo = editor.texto !== texto;
  mostrarArquivo();
  return true;
}

// Se o arquivo foi editado em outro programa e aqui não há mudanças, mostra a versão nova
async function sincronizar() {
  if (!aberto || aberto.sujo) return;
  const a = await api('arquivo?nome=' + encodeURIComponent(aberto.nome));
  if (a.versao !== aberto.versao && !aberto.sujo) { aberto.versao = a.versao; editor.abrir(a.texto, aberto.nome.endsWith('.py')); }
}

$('arquivo').onchange = tentar(async () => {
  const destino = $('arquivo').value;
  if (aberto?.sujo) {
    const r = await perguntar(`Salvar as mudanças em "${aberto.nome}"?`, [['sim', 'Salvar'], ['nao', 'Descartar'], ['', 'Cancelar']]);
    if (!r || (r === 'sim' && !await salvar())) { $('arquivo').value = aberto.nome; return; }
  }
  await abrirArquivo(destino);
});
$('salvar').onclick = tentar(salvar);
$('novo').onclick = tentar(async () => {
  let nome = prompt('Nome do novo programa:', 'meu_programa.py')?.trim();
  if (!nome) return;
  if (!nome.endsWith('.py')) nome += '.py';
  if (!await salvar()) return;
  // config.yaml na raiz do projeto, mesmo que o programa fique em uma subpasta
  const acima = nome.split('/').length - 1;
  const pasta = acima ? `Path(__file__).resolve().parents[${acima}]` : 'Path(__file__).parent';
  await api('salvar', { nome, versao: null, texto: `from pathlib import Path\n\nfrom roverlib import Rover\n\nCONFIG = ${pasta} / "config.yaml"\n\nwith Rover.from_config(CONFIG) as rover:\n    rover.move.forward(50, duration=1)\n` });
  listarArquivos((await api('arquivos', {})).arquivos);
  await abrirArquivo(nome);
});
addEventListener('focus', () => { sincronizar().catch(() => {}); });
addEventListener('beforeunload', ev => { if (aberto?.sujo) ev.preventDefault(); });

// ---------- execução ----------

let programa = { rodando: false }, mundo = null;

const executar = tentar(async () => {
  if (programa.rodando) return;
  if (!aberto?.nome.endsWith('.py')) throw new Error('Abra um arquivo .py para executar.');
  if (!await salvar()) return;
  await sincronizar();
  cena?.apagarRastro();
  document.activeElement?.blur();        // as próximas teclas são para o programa
  await api('executar', { arquivo: aberto.nome });
});
$('executar').onclick = executar;
$('parar').onclick = tentar(() => { $('parar').blur(); return api('parar', {}); });
$('pausar').onclick = tentar(() => { $('pausar').blur(); return api('relogio', { pausado: !mundo.pausado }); });
$('velocidade').onchange = tentar(() => { $('velocidade').blur(); return api('relogio', { velocidade: Number($('velocidade').value) }); });
$('reiniciar').onclick = tentar(() => { $('reiniciar').blur(); cena?.apagarRastro(); return api('reiniciar', {}); });
$('limpar').onclick = () => $('terminal').replaceChildren();
$('entrada').onsubmit = tentar(async ev => {
  ev.preventDefault();
  const texto = $('linha').value;
  $('linha').value = '';
  await api('entrada', { texto });
});

function escrever(partes) {
  const t = $('terminal');
  const noFim = t.scrollHeight - t.scrollTop - t.clientHeight < 40;
  for (const [, tipo, texto] of partes) {
    if (tipo === 'saida' && t.lastChild?.nodeType === Node.TEXT_NODE && t.lastChild.length < 4000) t.lastChild.appendData(texto);
    else t.append(tipo === 'saida' ? texto : el('span', { className: tipo, textContent: texto }));
  }
  while (t.childNodes.length > 400) t.firstChild.remove();
  if (noFim) t.scrollTop = t.scrollHeight;
}

// ---------- teclado ----------

const ESPECIAIS = { Enter: 13, Escape: 27, Backspace: 8, Tab: 9, ArrowLeft: 65361, ArrowUp: 65362, ArrowRight: 65363, ArrowDown: 65364 };
const DIRECAO = { w: [1, 1], s: [-1, -1], a: [-1, 1], d: [1, -1], ArrowUp: [1, 1], ArrowDown: [-1, -1], ArrowLeft: [-1, 1], ArrowRight: [1, -1] };
const digitando = alvo => alvo.closest?.('input, textarea, select, dialog, #terminal');
const manual = { teclas: new Set(), botao: null, pan: 0, ativo: false };

addEventListener('keydown', ev => {
  if ((ev.ctrlKey || ev.metaKey) && ev.key === 's') { ev.preventDefault(); return tentar(salvar)(); }
  if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') { ev.preventDefault(); return executar(); }
  if (ev.ctrlKey || ev.metaKey || ev.altKey || digitando(ev.target)) return;
  if (programa.rodando) {
    if (!programa.janelas.length || ev.key === 'Tab') return;
    const codigo = ev.key.length === 1 ? ev.key.codePointAt(0) : ESPECIAIS[ev.key];
    if (codigo === undefined) return;
    ev.preventDefault();
    api('tecla', { codigo }).catch(() => {});
  } else {
    const tecla = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key;
    if (!DIRECAO[tecla]) return;
    ev.preventDefault();
    if (!ev.repeat) { manual.teclas.add(tecla); dirigir(); }
  }
});
addEventListener('keyup', ev => { if (manual.teclas.delete(ev.key.length === 1 ? ev.key.toLowerCase() : ev.key)) dirigir(); });
addEventListener('blur', () => { manual.teclas.clear(); manual.botao = null; manual.pan = 0; });

// ---------- controle manual ----------

// O servidor para o Rover se os comandos deixarem de chegar; por isso eles são repetidos
function dirigir() {
  if (programa.rodando) return;
  let e = 0, d = 0;
  for (const [x, y] of [...[...manual.teclas].map(t => DIRECAO[t]), ...(manual.botao ? [manual.botao] : [])]) { e += x; d += y; }
  const potencia = Number($('potencia').value), limite = Math.max(1, Math.abs(e), Math.abs(d));
  const ativo = Boolean(e || d || manual.pan);
  if (!ativo && !manual.ativo) return;
  manual.ativo = ativo;
  api('controle', { esquerdo: e / limite * potencia, direito: d / limite * potencia, pan: manual.pan }).catch(() => {});
}
setInterval(() => { if (manual.ativo) dirigir(); }, 150);

const segurar = (botao, apertar, soltar) => {
  botao.addEventListener('pointerdown', ev => { botao.setPointerCapture(ev.pointerId); apertar(); dirigir(); });
  for (const t of ['pointerup', 'pointercancel']) botao.addEventListener(t, () => { soltar(); dirigir(); });
  botao.addEventListener('keydown', ev => { if ((ev.key === ' ' || ev.key === 'Enter') && !ev.repeat) { apertar(); dirigir(); } });
  for (const t of ['keyup', 'blur']) botao.addEventListener(t, () => { soltar(); dirigir(); });
};
for (const b of document.querySelectorAll('[data-mover]')) segurar(b, () => { manual.botao = b.dataset.mover.split(',').map(Number); }, () => { manual.botao = null; });
for (const b of document.querySelectorAll('[data-pan]')) segurar(b, () => { manual.pan = Number(b.dataset.pan); }, () => { manual.pan = 0; });
for (const b of document.querySelectorAll('[data-tilt]')) b.onclick = tentar(() => api('controle', { tilt: Math.round(mundo.tilt) + Number(b.dataset.tilt) }));
$('potencia').oninput = () => { $('potencia').previousElementSibling.textContent = $('potencia').value + '%'; };

// ---------- mundo ----------

let cena = null, objetos = [], carga = null, versao = null, carregando = false;

const mover = tentar(async (id, x, y) => {
  if (id === 'rover') return api('rover', { x, y, angulo: mundo.theta * 180 / Math.PI });
  await api('objeto', { id, x, y });
});

try {
  const { Cena } = await import('./cena.js');
  cena = new Cena($('tela'), inicio.rover, {
    podeMover: id => {
      if (id === 'rover' && programa.rodando) { avisar('Pare o programa para mudar o Rover de lugar.'); return false; }
      return true;
    },
    mover,
    clicar: (id, componente) => { selecionar(id); if (componente) mostrarComponente(componente); },
  });
} catch (e) {
  console.error(e);
  avisar('Este navegador não conseguiu abrir a vista 3D (WebGL). O resto do simulador continua funcionando.');
}

const carregarMundo = async () => {
  if (carregando) return;
  carregando = true;
  try {
    const r = await api('cenario');
    if (r.carga !== carga) {
      cena?.carregarSala(r.cenario);
      $('cenario').querySelector('[value=""]')?.remove();
      if (!r.id) $('cenario').prepend(el('option', { value: '', textContent: r.cenario.nome }));
      $('cenario').value = r.id ?? '';
      $('cenario').title = r.cenario.descricao;
      carga = r.carga;
      selecionar(null);
    }
    objetos = r.objetos;
    cena?.carregarObjetos(objetos);
    versao = r.versao;
    if (selecionado !== null && selecionado !== 'rover' && !objetos.some(o => o.id === selecionado)) selecionar(null);
  } finally { carregando = false; }
};

$('cenario').replaceChildren(...inicio.cenarios.map(c => el('option', { value: c.id, textContent: c.nome, title: c.descricao })));
$('cenario').onchange = tentar(async () => {
  const c = inicio.cenarios.find(x => x.id === $('cenario').value);
  try { await api('cenario', { nome: c.id }); avisar(c.descricao); }
  finally { carga = null; versao = null; $('cenario').blur(); }
});
$('importar').onclick = () => $('arquivo-cenario').click();
$('arquivo-cenario').onchange = tentar(async () => {
  const [f] = $('arquivo-cenario').files;
  $('arquivo-cenario').value = '';
  if (!f) return;
  let dados;
  try { dados = JSON.parse(await f.text()); } catch { throw new Error('Esse arquivo não é um cenário válido (JSON).'); }
  await api('cenario', { dados });
});

for (const b of document.querySelectorAll('[data-vista]')) b.onclick = () => {
  cena?.ver(b.dataset.vista);
  for (const o of document.querySelectorAll('[data-vista]')) o.setAttribute('aria-pressed', o === b);
  b.blur();
};
$('limpar-rastro').onclick = () => cena?.apagarRastro();

const NOVOS = { caixa: { comprimento: .3, largura: .2, altura: .25, cor: '#b08050' }, cilindro: { raio: .1, altura: .35, cor: '#2f6fb0' }, bola: { raio: .05, cor: '#c81e1e' } };
for (const b of document.querySelectorAll('[data-novo]')) b.onclick = tentar(async () => {
  // Aparece meio metro à frente do Rover, sem sair da sala
  const [a, l] = cena?.tamanho ?? [4, 4], limitar = (v, m) => Math.max(.2 - m / 2, Math.min(m / 2 - .2, v));
  const r = await api('objeto', { tipo: b.dataset.novo, ...NOVOS[b.dataset.novo],
    x: limitar(mundo.x + .6 * Math.cos(mundo.theta), a), y: limitar(mundo.y + .6 * Math.sin(mundo.theta), l) });
  await carregarMundo();
  selecionar(r.id);
});

// ---------- objeto selecionado ----------

let selecionado = null;

function selecionar(id) {
  selecionado = id;
  cena?.selecionar(id);
  const painel = $('selecao');
  painel.hidden = id === null;
  if (id === null) return;
  const deslizante = (rotulo, valor, min, max, passo, unidade, mudar) => {
    const saida = el('output', { textContent: valor + unidade });
    const campo = el('input', { type: 'range', min, max, step: passo });
    campo.value = valor;
    campo.oninput = () => { saida.textContent = campo.value + unidade; };
    campo.onchange = tentar(() => mudar(Number(campo.value)));
    return el('label', {}, rotulo + ' ', saida, campo);
  };
  const graus = v => ((Math.round(v) + 180) % 360 + 360) % 360 - 180;
  if (id === 'rover') {
    painel.replaceChildren(el('h3', { textContent: 'Rover' }),
      el('p', { className: 'dica', textContent: 'Arraste para escolher o ponto de partida.' }),
      deslizante('Direção', graus(mundo.theta * 180 / Math.PI), -180, 180, 5, '°', angulo => api('rover', { x: mundo.x, y: mundo.y, angulo })));
    return;
  }
  const o = objetos.find(x => x.id === id);
  const mudar = campo => valor => api('objeto', { id, [campo]: valor });
  const cm = (rotulo, campo, max) => deslizante(rotulo, Math.round(o[campo] * 100), 2, max, 1, ' cm', v => mudar(campo)(v / 100));
  const itens = [el('h3', { textContent: { caixa: 'Caixa', cilindro: 'Cilindro', bola: 'Bola' }[o.tipo] })];
  if (o.tipo === 'caixa') itens.push(cm('Comprimento', 'comprimento', 200), cm('Largura', 'largura', 200), cm('Altura', 'altura', 60), deslizante('Ângulo', graus(o.angulo), -180, 180, 5, '°', mudar('angulo')));
  else itens.push(cm('Raio', 'raio', 30), ...(o.tipo === 'cilindro' ? [cm('Altura', 'altura', 60)] : []));
  if (o.tipo === 'bola') {
    const caixa = el('input', { type: 'checkbox', checked: o.movel });
    caixa.onchange = tentar(() => mudar('movel')(caixa.checked));
    itens.push(el('label', {}, caixa, ' Passear pela sala'));
  }
  const cor = el('input', { type: 'color', value: o.cor });
  cor.onchange = tentar(() => mudar('cor')(cor.value));
  itens.push(el('label', {}, 'Cor ', cor),
    el('button', { textContent: 'Remover', onclick: tentar(async () => { await api('objeto', { id, remover: true }); selecionar(null); }) }));
  painel.replaceChildren(...itens);
}

// ---------- componentes ----------

const VALORES = {
  motores: m => `Agora: esquerdo ${m.comando.esquerdo.toFixed(0)}%, direito ${m.comando.direito.toFixed(0)}%`,
  l298n: m => `Agora: esquerdo ${m.comando.esquerdo.toFixed(0)}%, direito ${m.comando.direito.toFixed(0)}%`,
  lidar: m => `Agora: ${m.lidar === null ? 'sem retorno' : m.lidar.toFixed(0) + ' cm'}`,
  imu: m => `Agora: ${m.yaw.toFixed(0)}°, girando a ${m.giro.toFixed(0)}°/s`,
  pantilt: m => `Agora: PAN ${m.pan.toFixed(0)}°, TILT ${m.tilt.toFixed(0)}°`,
};
let componente = null, valorFicha = null;
function mostrarComponente(id) {
  componente = componente === id ? null : id;
  cena?.modelo.destacar(componente);
  for (const b of $('componentes').children) b.setAttribute('aria-pressed', b.dataset.id === componente);
  if (!componente) { valorFicha = null; $('ficha').replaceChildren(); return; }
  const c = COMPONENTES[id];
  valorFicha = VALORES[id] ? el('p') : null;
  $('ficha').replaceChildren(el('h3', { textContent: c.nome }), el('p', { textContent: c.texto }),
    el('p', { className: 'dica', textContent: 'Ligação: ' + c.ligacao }), ...(valorFicha ? [valorFicha] : []), ...(c.codigo ? [el('pre', { textContent: c.codigo })] : []));
}
$('componentes').append(...Object.entries(COMPONENTES).map(([id, c]) => {
  const b = el('button', { textContent: c.nome.replace(/ \(.*/, ''), onclick: () => mostrarComponente(id) });
  b.dataset.id = id;
  b.setAttribute('aria-pressed', false);
  return b;
}));

// ---------- ajustes ----------

$('ruido').onchange = tentar(() => api('ajustes', { ruido: $('ruido').checked }));
const ajustes = [...document.querySelectorAll('[data-ajuste]')];
const mostrarAjuste = c => { c.previousElementSibling.textContent = c.value + c.dataset.unidade; };
for (const c of ajustes) {
  c.oninput = () => mostrarAjuste(c);
  c.onchange = tentar(() => api('ajustes', { [c.dataset.ajuste]: Number(c.value) }));
}

// ---------- câmera e janelas ----------

async function mostrarImagem(img, url) {
  const r = await fetch(url);
  if (!r.ok) return;
  const nova = URL.createObjectURL(await r.blob()), antiga = img.src;
  img.src = nova;
  await img.decode().catch(() => {});
  if (antiga.startsWith('blob:')) URL.revokeObjectURL(antiga);
}
const esperar = ms => new Promise(ok => setTimeout(ok, ms));
(async () => {
  for (;;) {
    const t = performance.now();
    if (!document.hidden) await mostrarImagem($('camera'), '/api/camera.jpg').catch(() => esperar(1000));
    await esperar(Math.max(10, 80 - (performance.now() - t)));
  }
})();

const janelas = new Map();
function mostrarJanelas(lista) {
  $('janelas').hidden = !lista.length;
  const nomes = new Set(lista.map(j => j.nome));
  for (const [nome, j] of janelas) if (!nomes.has(nome)) { j.caixa.remove(); janelas.delete(nome); }
  for (const { nome, versao: v, controles } of lista) {
    let j = janelas.get(nome);
    if (!j) {
      j = { img: el('img', { alt: `Janela ${nome} do programa`, hidden: true }), versao: 0, controles: new Map() };
      j.caixa = el('div', { className: 'janela' }, el('h3', { textContent: nome }), j.img);
      janelas.set(nome, j);
      $('lista-janelas').append(j.caixa);
    }
    for (const c of controles) {
      let d = j.controles.get(c.nome);
      if (!d) {
        const campo = el('input', { type: 'range', min: 0, max: c.maximo }), saida = el('output');
        campo.oninput = () => { saida.textContent = campo.value; api('deslizante', { janela: nome, nome: c.nome, valor: Number(campo.value) }).catch(() => {}); };
        d = { campo, saida };
        j.controles.set(c.nome, d);
        j.caixa.append(el('label', {}, c.nome + ' ', saida, campo));
      }
      if (document.activeElement !== d.campo) { d.campo.value = c.valor; d.saida.textContent = c.valor; }
    }
    if (v !== j.versao && !j.buscando) {
      j.buscando = true;
      j.versao = v;
      j.img.hidden = false;
      mostrarImagem(j.img, '/api/janela.jpg?nome=' + encodeURIComponent(nome)).catch(() => {}).finally(() => { j.buscando = false; });
    }
  }
}

// ---------- instrumentos ----------

const historico = [];
function desenharGrafico() {
  const tela = $('grafico'), c = tela.getContext('2d'), estilo = getComputedStyle(document.body);
  const { width: l, height: a } = tela, y = v => a - 4 - Math.min(v, 300) / 300 * (a - 8);
  c.clearRect(0, 0, l, a);
  c.strokeStyle = estilo.getPropertyValue('--borda');
  c.beginPath();
  for (const v of [100, 200]) { c.moveTo(0, y(v)); c.lineTo(l, y(v)); }
  c.stroke();
  c.strokeStyle = estilo.getPropertyValue('--marca');
  c.lineWidth = 2;
  c.beginPath();
  const fim = historico.at(-1)?.[0] ?? 0;
  let caneta = false;
  for (const [t, v] of historico) {
    if (v === null) { caneta = false; continue; }
    const x = l - (fim - t) / 15 * l;
    if (caneta) c.lineTo(x, y(v)); else c.moveTo(x, y(v));
    caneta = true;
  }
  c.stroke();
  c.lineWidth = 1;
}

function mostrarMundo(m) {
  $('d-lidar').textContent = m.lidar === null ? 'sem retorno' : `${m.lidar.toFixed(0)} cm`;
  $('d-giro').textContent = `${m.yaw.toFixed(0)}° (${m.giro.toFixed(0)}°/s)`;
  $('d-pan').textContent = `pan ${m.pan.toFixed(0)}°, tilt ${m.tilt.toFixed(0)}°`;
  $('d-pos').textContent = `x ${m.x.toFixed(2)} m, y ${m.y.toFixed(2)} m`;
  $('d-andou').textContent = `${m.andou.toFixed(2)} m, ${m.colisoes} ${m.colisoes === 1 ? 'batida' : 'batidas'}`;
  for (const [id, lado] of [['esq', 'esquerdo'], ['dir', 'direito']]) {
    const v = m.comando[lado], barra = $('m-' + id).style;
    barra.left = (v < 0 ? 50 + v / 2 : 50) + '%';
    barra.width = Math.abs(v) / 2 + '%';
    $('v-' + id).textContent = v.toFixed(0) + '%';
  }
  if (m.t < (historico.at(-1)?.[0] ?? 0)) historico.length = 0;
  if (!m.pausado) historico.push([m.t, m.lidar]);
  while (historico.length && historico[0][0] < m.t - 15) historico.shift();
  desenharGrafico();

  $('pausar').setAttribute('aria-pressed', m.pausado);
  $('pausar').textContent = m.pausado ? 'Continuar' : 'Pausar';
  if (document.activeElement !== $('velocidade')) $('velocidade').value = m.velocidade;
  $('ruido').checked = m.ajustes.ruido;
  for (const c of ajustes) if (document.activeElement !== c) { c.value = m.ajustes[c.dataset.ajuste]; mostrarAjuste(c); }
  if (valorFicha) valorFicha.textContent = VALORES[componente](m);
}

function mostrarPrograma(p) {
  const mudou = p.rodando !== programa.rodando || p.parando !== programa.parando;
  programa = p;
  mostrarJanelas(p.janelas);
  if (!mudou) return;
  $('executar').disabled = p.rodando;
  $('parar').disabled = !p.rodando;
  $('parar').textContent = p.parando ? '■ Forçar' : '■ Parar';
  $('linha').disabled = $('entrada').querySelector('button').disabled = !p.rodando;
  for (const b of $('manual').querySelectorAll('button')) b.disabled = p.rodando;
  if (p.rodando) { manual.teclas.clear(); manual.botao = null; manual.pan = 0; manual.ativo = false; }
}

function situacao(m, p) {
  if (m.pausado) return 'Pausado';
  if (m.colisao) return 'Encostado em um obstáculo';
  if (m.cabo) return 'Câmera no limite do cabo';
  return p.parando ? 'Parando…' : p.rodando ? `Executando ${p.arquivo}` : 'Pronto';
}

let reconectou = false;
const eventos = new EventSource('/api/eventos');
eventos.onmessage = ev => {
  const e = JSON.parse(ev.data);
  if (reconectou) { $('terminal').replaceChildren(); reconectou = false; }     // o servidor reenvia tudo
  mundo = e.mundo;
  if (e.terminal.length) escrever(e.terminal);
  if (mundo.versao !== versao && !cena?.arrasto) carregarMundo().catch(() => {});
  cena?.atualizar(mundo);
  mostrarMundo(mundo);
  mostrarPrograma(e.programa);
  const s = situacao(mundo, e.programa);
  if ($('situacao').textContent !== s) $('situacao').textContent = s;
};
eventos.onerror = () => { reconectou = true; $('situacao').textContent = 'Sem conexão com o simulador'; };

listarArquivos(inicio.arquivos);
if (inicio.principal) tentar(abrirArquivo)(inicio.principal);
else avisar('Este projeto ainda não tem programas. Clique em "Novo" para criar um.');
