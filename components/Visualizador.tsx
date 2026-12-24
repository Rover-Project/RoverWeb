"use client";

import Link from "next/link";
import { useTheme } from "next-themes";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from "react";
import {
  buscarComponente, categorias, classeStatus, comparar, componenteDaPeca, componentes, imagemDe, localizar, reais,
  subtotal, temPosicao, totais, type Componente, type Local3D,
} from "@/lib/componentes";
import type { CenaRover, Peca3D, Vista } from "@/lib/visualizador/cena";
import { arquivoDoModelo, GRUPOS, metaPeca, type MetaPeca, type Montagem } from "@/lib/visualizador/pecas";
import { site, withBase } from "@/lib/site";
import { EyeIcon, EyeOffIcon } from "./icons";

type Peca = Peca3D & MetaPeca;
type Aba = "componentes" | "pecas";
type Filtro = "todos" | "comprar" | "tenho";

/** A lista de compras corresponde a esta montagem. */
const PADRAO: Montagem = { versao: "slam", tracao: "4x4", mesa: "180" };
const GUARDADO = "rover-visualizador";
const VISTAS: [Vista, string][] = [["iso", "Iso"], ["frente", "Frente"], ["lado", "Lado"], ["topo", "Topo"], ["baixo", "Baixo"]];
const FILTROS: [Filtro, string][] = [["todos", "Todos"], ["comprar", "A comprar"], ["tenho", "Já tenho"]];

function lerMontagem(): Montagem {
  try {
    const m = JSON.parse(localStorage.getItem(GUARDADO) ?? "");
    return {
      versao: m.versao === "modular" ? "modular" : "slam",
      tracao: m.tracao === "direcao" ? "direcao" : "4x4",
      mesa: m.mesa === "220" ? "220" : "180",
    };
  } catch {
    return PADRAO;
  }
}

export function Visualizador() {
  const { resolvedTheme } = useTheme();
  const tela = useRef<HTMLDivElement>(null);
  const painel = useRef<HTMLElement>(null);
  const ficha = useRef<HTMLElement>(null);
  const [cena, setCena] = useState<CenaRover | null>(null);
  const [montagem, setMontagem] = useState<Montagem | null>(null);
  const [pecas, setPecas] = useState<Peca[]>([]);
  const [aviso, setAviso] = useState<string | null>("Carregando modelo…");
  const [falhou, setFalhou] = useState(false);
  const [tentativa, setTentativa] = useState(0);

  const [aba, setAba] = useState<Aba>("componentes");
  const [painelAberto, setPainelAberto] = useState(false); // só vale no celular
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [compId, setCompId] = useState<string | null>(null);
  const [pecaChave, setPecaChave] = useState<string | null>(null);

  const [ocultas, setOcultas] = useState<ReadonlySet<string>>(new Set());
  const [explosao, setExplosao] = useState(0);
  const [estercamento, setEstercamento] = useState(0);
  const [arestas, setArestas] = useState(true);
  const [semParedes, setSemParedes] = useState(false);
  const [soImpressas, setSoImpressas] = useState(false);
  const [tampaAberta, setTampaAberta] = useState(false);
  const [raioX, setRaioX] = useState(true);

  const componente = buscarComponente(compId);
  const peca = pecas.find((p) => p.chave === pecaChave);
  const local = useMemo(() => (componente ? localizar(componente, pecas) : null), [componente, pecas]);

  const escolherComponente = useCallback((id: string | null) => {
    setCompId(id);
    setPecaChave(null);
    setPainelAberto(false);
    setRaioX(true);
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("c", id);
    else url.searchParams.delete("c");
    window.history.replaceState(window.history.state, "", url);
  }, []);

  const escolherPeca = useCallback((chave: string | null) => {
    escolherComponente(null);
    setPecaChave(chave);
  }, [escolherComponente]);

  /** Toque direto no robô: a peça já está à vista, então dispensa o raio-X. */
  const tocarPeca = useCallback((chave: string | null) => {
    escolherPeca(chave);
    setRaioX(false);
  }, [escolherPeca]);

  // Montagem inicial: a guardada, ou a da lista quando a página abre em um componente (?c=...)
  useEffect(() => {
    const c = buscarComponente(new URLSearchParams(window.location.search).get("c"));
    if (c) setCompId(c.id);
    setMontagem(c ? PADRAO : lerMontagem());
  }, []);

  // O three.js só é baixado nesta página
  useEffect(() => {
    let viva = true;
    let nova: CenaRover | null = null;
    import("@/lib/visualizador/cena")
      .then(({ CenaRover }) => {
        if (!viva || !tela.current) return;
        nova = new CenaRover(tela.current, tocarPeca);
        setCena(nova);
      })
      .catch(() => {
        if (viva) setAviso("Não foi possível iniciar o 3D. Verifique se o WebGL está ativo no navegador. A lista ao lado funciona sem ele.");
      });
    return () => {
      viva = false;
      nova?.destruir();
      setCena(null);
    };
  }, [tocarPeca]);

  useEffect(() => cena?.tema(resolvedTheme === "dark"), [cena, resolvedTheme]);

  // Centraliza o robô no espaço que o painel e a ficha deixam livre
  const temFicha = Boolean(componente || peca);
  useEffect(() => {
    if (!cena) return;
    const medir = () => {
      const largo = window.innerWidth > 900;
      const f = ficha.current;
      cena.definirMargens(largo ? painel.current?.offsetWidth ?? 0 : 0, largo ? f?.offsetWidth ?? 0 : 0, largo ? 0 : f?.offsetHeight ?? 0);
    };
    medir();
    window.addEventListener("resize", medir);
    return () => window.removeEventListener("resize", medir);
  }, [cena, temFicha, compId, pecaChave]);

  useEffect(() => {
    if (!cena || !montagem) return;
    let atual = true;
    setAviso("Carregando modelo…");
    setFalhou(false);
    cena
      .carregar(withBase(`/modelos/${arquivoDoModelo(montagem)}`), (kb) => atual && setAviso(`Carregando modelo… ${kb} KB`))
      .then((lista) => {
        if (!atual || !lista) return;
        setPecas(lista.map((p) => ({ ...p, ...metaPeca(p.chave, montagem) })));
        setAviso(null);
        cena.vista("iso");
      })
      .catch(() => {
        if (!atual) return;
        setAviso("Não foi possível carregar o modelo.");
        setFalhou(true);
      });
    return () => {
      atual = false;
    };
  }, [cena, montagem, tentativa]);

  const visivel = useCallback(
    (p: Peca) => !ocultas.has(p.chave) && !(semParedes && p.chave.startsWith("parede_")) && !(soImpressas && !p.impressa),
    [ocultas, semParedes, soImpressas],
  );

  useEffect(() => {
    cena?.aplicar({
      ocultas: new Set(pecas.filter((p) => !visivel(p)).map((p) => p.chave)),
      destaque: new Set(local ? local.chaves : pecaChave ? [pecaChave] : []),
      raioX,
      explosao: explosao / 100,
      estercamento: montagem?.tracao === "direcao" ? estercamento : 0,
      arestas,
      tampaAberta,
    });
  }, [cena, pecas, visivel, local, pecaChave, raioX, explosao, estercamento, montagem, arestas, tampaAberta]);

  const mudarMontagem = (m: Partial<Montagem>) => {
    const nova = { ...(montagem ?? PADRAO), ...m };
    setMontagem(nova);
    setPecaChave(null);
    setOcultas(new Set());
    setEstercamento(0);
    if (nova.mesa === "220") setSemParedes(false); // as paredes fazem parte do chassi monobloco
    try {
      localStorage.setItem(GUARDADO, JSON.stringify(nova));
    } catch {}
  };

  const alternar = (chaves: string[]) =>
    setOcultas((antes) => {
      const nova = new Set(antes);
      const algumaVisivel = chaves.some((k) => !antes.has(k));
      for (const k of chaves) algumaVisivel ? nova.add(k) : nova.delete(k);
      return nova;
    });

  const mostrarTudo = () => {
    setOcultas(new Set());
    setSemParedes(false);
    setSoImpressas(false);
  };

  const mt = montagem ?? PADRAO;
  return (
    <div className="viz">
      <div className="viz-topo">
        <h1>Rover em 3D</h1>
        {pecas.length > 0 && <span className="viz-conta">{pecas.filter((p) => p.impressa).length} peças impressas</span>}
        <div className="viz-montagem">
          <Segmento rotulo="Versão" valor={mt.versao} opcoes={[["slam", "SLAM"], ["modular", "Modular"]]} mudar={(versao) => mudarMontagem({ versao })} />
          <Segmento rotulo="Tração" valor={mt.tracao} opcoes={[["4x4", "4×4"], ["direcao", "Direção"]]} mudar={(tracao) => mudarMontagem({ tracao })} />
          <Segmento rotulo="Mesa da impressora" valor={mt.mesa} opcoes={[["180", "Mesa 180"], ["220", "Mesa 220"]]} mudar={(mesa) => mudarMontagem({ mesa })} />
        </div>
      </div>

      <div className="viz-palco">
        <div className="viz-tela" ref={tela} role="img" aria-label="Modelo 3D do Rover. Use a lista para localizar cada componente." />
        {aviso && (
          <div className="viz-aviso" role="status">
            <p>{aviso}</p>
            {falhou && <button type="button" onClick={() => setTentativa((t) => t + 1)}>Tentar de novo</button>}
          </div>
        )}

        <button type="button" className="viz-abrir" aria-expanded={painelAberto} onClick={() => setPainelAberto((a) => !a)}>
          {painelAberto ? "Fechar lista" : "Componentes e peças"}
        </button>
        <aside className="viz-painel" data-aberto={painelAberto} ref={painel} aria-label="Componentes e peças do robô">
          <div className="viz-abas">
            <button type="button" aria-pressed={aba === "componentes"} onClick={() => setAba("componentes")}>Componentes</button>
            <button type="button" aria-pressed={aba === "pecas"} onClick={() => setAba("pecas")}>Peças do modelo</button>
          </div>
          {aba === "componentes" ? (
            <ListaComponentes
              filtro={filtro} mudarFiltro={setFiltro} selecionado={compId}
              escolher={(id) => escolherComponente(id === compId ? null : id)} chaves={pecas.map((p) => p.chave)}
            />
          ) : (
            <ListaPecas pecas={pecas} visivel={visivel} selecionada={pecaChave} escolher={(k) => { escolherPeca(k); setPainelAberto(false); }} alternar={alternar} mostrarTudo={mostrarTudo} />
          )}
        </aside>

        {temFicha && (
          <Cartao caixa={ficha} fechar={() => escolherPeca(null)}>
            {componente && local ? (
              <FichaComponente c={componente} local={local} carregado={pecas.length > 0} raioX={raioX} mudarRaioX={setRaioX} />
            ) : peca ? (
              <FichaPeca p={peca} verComponente={escolherComponente} raioX={raioX} mudarRaioX={setRaioX} />
            ) : null}
          </Cartao>
        )}
      </div>

      <div className="viz-ferramentas" role="group" aria-label="Ferramentas do modelo">
        {VISTAS.map(([v, nome]) => <button type="button" key={v} onClick={() => cena?.vista(v)}>{nome}</button>)}
        <span className="viz-sep" />
        <label>Explodir <input type="range" min={0} max={100} value={explosao} onChange={(e) => setExplosao(+e.target.value)} /></label>
        {mt.tracao === "direcao" && (
          <label>Esterçar <input type="range" min={-25} max={25} value={estercamento} onChange={(e) => setEstercamento(+e.target.value)} /></label>
        )}
        <span className="viz-sep" />
        <Alternador ligado={arestas} mudar={setArestas}>Arestas</Alternador>
        <Alternador ligado={semParedes} mudar={setSemParedes} inativo={mt.mesa === "220"}>Sem paredes</Alternador>
        <Alternador ligado={soImpressas} mudar={setSoImpressas}>Só impressas</Alternador>
        <Alternador ligado={tampaAberta} mudar={setTampaAberta}>Abrir tampa das pilhas</Alternador>
      </div>
    </div>
  );
}

function Segmento<T extends string>({ rotulo, valor, opcoes, mudar }: { rotulo: string; valor: T; opcoes: [T, string][]; mudar: (v: T) => void }) {
  return (
    <div className="viz-seg" role="group" aria-label={rotulo}>
      {opcoes.map(([v, nome]) => (
        <button type="button" key={v} aria-pressed={v === valor} onClick={() => v !== valor && mudar(v)}>{nome}</button>
      ))}
    </div>
  );
}

function Alternador({ ligado, mudar, inativo, children }: { ligado: boolean; mudar: (v: boolean) => void; inativo?: boolean; children: ReactNode }) {
  return <button type="button" aria-pressed={ligado} disabled={inativo} onClick={() => mudar(!ligado)}>{children}</button>;
}

function Cartao({ caixa, fechar, children }: { caixa: RefObject<HTMLElement | null>; fechar: () => void; children: ReactNode }) {
  return (
    <section className="viz-cartao" ref={caixa} aria-label="Detalhes" aria-live="polite">
      <button type="button" className="viz-fechar" onClick={fechar} aria-label="Fechar detalhes">✕</button>
      {children}
    </section>
  );
}

const Status = ({ c }: { c: Componente }) => (
  <span className="comp-status" data-status={classeStatus(c.status)}>{c.status}</span>
);

function ListaComponentes({ filtro, mudarFiltro, selecionado, escolher, chaves }: {
  filtro: Filtro; mudarFiltro: (f: Filtro) => void; selecionado: string | null; escolher: (id: string) => void; chaves: string[];
}) {
  const lista = componentes.filter((c) => filtro === "todos" || (classeStatus(c.status) === "comprar") === (filtro === "comprar"));
  const t = totais();
  const dif = chaves.length ? comparar(chaves) : { faltam: [], sobram: [] };
  return (
    <>
      <div className="viz-resumo">
        <p><strong>{reais(t.falta)}</strong> falta comprar{t.semPreco > 0 && `, mais ${t.semPreco} itens sem preço`}</p>
        <div className="viz-filtros" role="group" aria-label="Filtrar por status">
          {FILTROS.map(([f, nome]) => <button type="button" key={f} aria-pressed={f === filtro} onClick={() => mudarFiltro(f)}>{nome}</button>)}
        </div>
      </div>
      <div className="viz-rolagem">
        {(dif.faltam.length > 0 || dif.sobram.length > 0) && (
          <details className="viz-dif" open>
            <summary>Esta montagem difere da lista</summary>
            {dif.faltam.length > 0 && <p><b>Faltam na lista:</b> {dif.faltam.join(", ")}</p>}
            {dif.sobram.length > 0 && <p><b>Sobram:</b> {dif.sobram.join(", ")}</p>}
          </details>
        )}
        {categorias.map((cat) => {
          const itens = lista.filter((c) => c.categoria === cat);
          if (!itens.length) return null;
          return (
            <section key={cat}>
              <h2>{cat}</h2>
              <ul>
                {itens.map((c) => {
                  const img = imagemDe(c);
                  return (
                    <li key={c.id}>
                      <button type="button" className="viz-comp" aria-pressed={c.id === selecionado} onClick={() => escolher(c.id)}>
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        {img && <img src={img} alt="" width={64} height={44} loading="lazy" />}
                        <span className="viz-comp-nome">{c.nome}</span>
                        <span className="viz-comp-meta">{c.qtd} × <Status c={c} /></span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
        {site.listaComponentes && (
          <p className="viz-rodape"><Link href={site.listaComponentes}>Ver a lista completa em uma página</Link></p>
        )}
      </div>
    </>
  );
}

function ListaPecas({ pecas, visivel, selecionada, escolher, alternar, mostrarTudo }: {
  pecas: Peca[]; visivel: (p: Peca) => boolean; selecionada: string | null; escolher: (k: string) => void;
  alternar: (k: string[]) => void; mostrarTudo: () => void;
}) {
  return (
    <>
      <div className="viz-resumo viz-resumo-linha">
        <p>{pecas.length} peças</p>
        <button type="button" className="viz-link" onClick={mostrarTudo}>Mostrar tudo</button>
      </div>
      <div className="viz-rolagem">
        {GRUPOS.map((g) => {
          const itens = pecas.filter((p) => p.grupo === g);
          if (!itens.length) return null;
          return (
            <section key={g}>
              <h2>{g} <button type="button" className="viz-link" onClick={() => alternar(itens.map((p) => p.chave))} aria-label={`Ocultar ou mostrar ${g}`}>ocultar/mostrar</button></h2>
              <ul>
                {itens.map((p) => (
                  <li key={p.chave} className="viz-peca" data-oculta={!visivel(p)}>
                    <button type="button" className="viz-peca-nome" aria-pressed={p.chave === selecionada} onClick={() => escolher(p.chave)}>
                      <i style={{ background: p.cor }} /> <span>{p.nome}</span> {!p.impressa && <small>comprada</small>}
                    </button>
                    <button type="button" className="viz-olho" onClick={() => alternar([p.chave])} aria-label={`${visivel(p) ? "Ocultar" : "Mostrar"} ${p.nome}`}>
                      {visivel(p) ? <EyeIcon /> : <EyeOffIcon />}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </>
  );
}

function textoLocal(local: Local3D, c: Componente): string {
  if (/^filamento/.test(c.id)) return "Em destaque: todas as peças impressas.";
  const n = local.chaves.length;
  if (local.tipo === "peca") return n === 1 ? "Em destaque no robô." : `Em destaque no robô (${n} peças do modelo).`;
  if (local.tipo === "perto") return "Não foi modelado. Em destaque, as peças onde ele é montado.";
  return temPosicao(c) ? "Não é usado nesta montagem." : "Não foi modelado: a posição no robô ainda não está definida no modelo 3D.";
}

function FichaComponente({ c, local, carregado, raioX, mudarRaioX }: {
  c: Componente; local: Local3D; carregado: boolean; raioX: boolean; mudarRaioX: (v: boolean) => void;
}) {
  const img = imagemDe(c);
  const sub = subtotal(c);
  return (
    <>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {img && <img src={img} alt={`Desenho: ${c.nome}`} width={320} height={220} />}
      <div className="viz-cartao-corpo">
        <h2>{c.nome}</h2>
        <p className="viz-cartao-meta">{c.qtd} × <Status c={c} /></p>
        {c.especificacao && <p>{c.especificacao}</p>}
        {c.observacoes && <p className="viz-suave">{c.observacoes}</p>}
        {sub !== null && <p><strong>{reais(sub)}</strong>{c.qtd > 1 && ` (${c.qtd} × ${reais(c.preco!)})`}</p>}
        {carregado && <p className="viz-local" data-tipo={local.tipo}>{textoLocal(local, c)}</p>}
        {local.nota && <p className="viz-local" data-tipo="nota">{local.nota}</p>}
        <div className="viz-acoes">
          {local.chaves.length > 0 && <Alternador ligado={raioX} mudar={mudarRaioX}>Raio-X</Alternador>}
          {c.link && <a href={c.link} target="_blank" rel="noopener noreferrer">{c.loja} ↗</a>}
        </div>
      </div>
    </>
  );
}

function FichaPeca({ p, verComponente, raioX, mudarRaioX }: {
  p: Peca; verComponente: (id: string) => void; raioX: boolean; mudarRaioX: (v: boolean) => void;
}) {
  const comp = p.impressa ? undefined : componenteDaPeca(p.chave);
  const img = comp && imagemDe(comp);
  const [x, y, z] = p.dimensoes.map((d) => d.toLocaleString("pt-BR", { maximumFractionDigits: 1 }));
  return (
    <>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {img && <img src={img} alt={`Desenho: ${comp.nome}`} width={320} height={220} />}
      <div className="viz-cartao-corpo">
        <h2>{p.nome}</h2>
        <p className="viz-suave">{p.impressa ? `Peça impressa, ${p.grupo.toLowerCase()}` : "Componente comprado"}</p>
        <p>Dimensões: <strong>{x} × {y} × {z} mm</strong></p>
        {p.arquivo && <p className="viz-suave">Arquivo: <code>{p.arquivo}</code> (.stl / .step)</p>}
        {!comp && !p.impressa && <p className="viz-local" data-tipo="nota">Ainda não está na lista de componentes.</p>}
        <div className="viz-acoes">
          <Alternador ligado={raioX} mudar={mudarRaioX}>Raio-X</Alternador>
          {comp && <button type="button" onClick={() => verComponente(comp.id)}>Ver na lista</button>}
        </div>
      </div>
    </>
  );
}
