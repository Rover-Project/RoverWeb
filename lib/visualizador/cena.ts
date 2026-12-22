/**
 * Cena 3D do visualizador (three.js), sem React: carrega um .glb, separa as peças e
 * aplica o estado pedido pela interface (visibilidade, destaque, explosão, direção).
 * Unidades: os .glb estão em metros; a cena, em milímetros.
 * Eixos: robô (x frente, y lateral, z altura) -> cena (x, z, -y).
 */
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

export type Vista = "iso" | "frente" | "lado" | "topo" | "baixo";
export type Peca3D = { chave: string; cor: string; dimensoes: [number, number, number] };
export type EstadoCena = {
  ocultas: ReadonlySet<string>;
  destaque: ReadonlySet<string>;
  /** Deixa translúcido tudo o que não está em destaque. */
  raioX: boolean;
  explosao: number;
  estercamento: number;
  arestas: boolean;
  tampaAberta: boolean;
};

type Malha = THREE.Mesh<THREE.BufferGeometry, THREE.Material>;
type Peca = {
  chave: string;
  no: THREE.Object3D;
  malhas: Malha[];
  casa: THREE.Vector3;
  giro: THREE.Quaternion;
  direcao: THREE.Vector3;
  cor: THREE.Color;
  normal: THREE.Material;
  selecionada: THREE.Material;
  fantasma: THREE.Material;
};
type Modelo = { raiz: THREE.Group; pecas: Peca[]; centro: THREE.Vector3; tamanho: number; chao: number };

const VISTAS: Record<Vista, [number, number, number]> = {
  iso: [1, 0.75, 1.1],
  frente: [1, 0.08, 0],
  lado: [0, 0.08, 1],
  topo: [0.001, 1, 0],
  baixo: [0.6, -1, 0.8],
};

// Geometria da direção, em mm no sistema do robô
const PINO = [60, 83]; // pino-mestre
const BRACO = [45.2, 72.75]; // ponta do braço da manga
const SERVO_X = 60.2;

export class CenaRover {
  private renderer: THREE.WebGLRenderer;
  private cena = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(35, 1, 1, 5000);
  private controles: OrbitControls;
  private carregador = new GLTFLoader();
  private modelos = new Map<string, Promise<Modelo>>();
  private modelo: Modelo | null = null;
  private pedido = 0;
  private grade: THREE.GridHelper | null = null;
  private linha = new THREE.LineBasicMaterial({ transparent: true, opacity: 0.55 });
  private linhaFantasma = new THREE.LineBasicMaterial({ transparent: true, opacity: 0.14, depthWrite: false });
  private observador: ResizeObserver;
  private quadro = 0;
  private sujo = true;
  private margens = { esquerda: 0, direita: 0, baixo: 0 };
  private toque: [number, number] | null = null;

  constructor(private alvo: HTMLElement, private aoTocar: (chave: string | null) => void) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    alvo.appendChild(this.renderer.domElement);

    this.controles = new OrbitControls(this.camera, this.renderer.domElement);
    this.controles.enableDamping = true;
    this.controles.dampingFactor = 0.12;
    this.controles.addEventListener("change", () => (this.sujo = true));

    this.cena.add(new THREE.HemisphereLight(0xffffff, 0x8a929c, 2.5));
    const sol = new THREE.DirectionalLight(0xffffff, 2.2);
    sol.position.set(300, 500, 250);
    const apoio = new THREE.DirectionalLight(0xffffff, 0.9);
    apoio.position.set(-300, 200, -300);
    this.cena.add(sol, apoio);

    const tela = this.renderer.domElement;
    tela.addEventListener("pointerdown", (e) => (this.toque = [e.clientX, e.clientY]));
    tela.addEventListener("pointerup", this.tocar);
    this.observador = new ResizeObserver(() => this.redimensionar());
    this.observador.observe(alvo);
    this.redimensionar();

    const laco = () => {
      this.quadro = requestAnimationFrame(laco);
      this.controles.update();
      if (!this.sujo) return; // só desenha quando algo mudou
      this.sujo = false;
      if (this.grade) this.grade.visible = this.camera.position.y > this.grade.position.y;
      this.renderer.render(this.cena, this.camera);
    };
    laco();
  }

  /** Troca o modelo mostrado. Devolve null se outro pedido chegou enquanto este carregava. */
  async carregar(url: string, progresso: (kb: number) => void): Promise<Peca3D[] | null> {
    const pedido = ++this.pedido;
    let promessa = this.modelos.get(url);
    if (!promessa) {
      promessa = this.carregador
        .loadAsync(url, (e) => pedido === this.pedido && progresso(Math.round(e.loaded / 1024)))
        .then((g) => this.montar(g.scene));
      this.modelos.set(url, promessa);
      promessa.catch(() => this.modelos.delete(url)); // permite tentar de novo
    }
    const modelo = await promessa;
    if (pedido !== this.pedido) return null;

    if (this.modelo) this.cena.remove(this.modelo.raiz);
    this.modelo = modelo;
    this.cena.add(modelo.raiz);
    if (this.grade) this.grade.position.y = modelo.chao;
    this.sujo = true;
    return modelo.pecas.map((p) => ({
      chave: p.chave,
      cor: `#${p.cor.getHexString()}`,
      dimensoes: p.no.userData.dimensoes as [number, number, number],
    }));
  }

  private montar(gltf: THREE.Group): Modelo {
    const raiz = new THREE.Group();
    raiz.scale.setScalar(1000);
    raiz.add(gltf);
    raiz.updateMatrixWorld(true);

    let conjunto: THREE.Object3D = gltf;
    while (conjunto.children.length === 1 && !(conjunto.children[0] as THREE.Mesh).isMesh) conjunto = conjunto.children[0];

    const porChave = new Map<string, { no: THREE.Object3D; malhas: Malha[] }>();
    gltf.traverse((o) => {
      if (!(o as THREE.Mesh).isMesh) return;
      let no = o;
      while (no.parent && no.parent !== conjunto) no = no.parent;
      const chave = no.name || o.name;
      const item = porChave.get(chave) ?? { no, malhas: [] };
      item.malhas.push(o as Malha);
      porChave.set(chave, item);
    });

    const tudo = new THREE.Box3().setFromObject(raiz);
    const centro = tudo.getCenter(new THREE.Vector3());
    const pecas = [...porChave].map(([chave, { no, malhas }]): Peca => {
      const caixa = new THREE.Box3().setFromObject(no);
      const t = caixa.getSize(new THREE.Vector3());
      no.userData.dimensoes = [t.x, t.z, t.y];
      const afastar = caixa.getCenter(new THREE.Vector3()).sub(centro);
      afastar.y *= 1.4;
      const inversa = no.parent!.matrixWorld.clone().invert();
      const direcao = centro.clone().add(afastar).applyMatrix4(inversa).sub(centro.clone().applyMatrix4(inversa));

      const original = malhas[0].material as THREE.MeshStandardMaterial;
      const cor = original.color?.clone() ?? new THREE.Color(0xcccccc);
      const normal = new THREE.MeshStandardMaterial({
        color: cor, roughness: 0.55, metalness: 0.05,
        polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
      });
      const selecionada = normal.clone();
      selecionada.color.set(0xfe8003);
      selecionada.emissive.set(0xfe8003);
      selecionada.emissiveIntensity = 0.25;
      const fantasma = new THREE.MeshStandardMaterial({ color: cor, transparent: true, opacity: 0.09, depthWrite: false });
      for (const m of malhas) {
        const arestas = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 28), this.linha);
        m.userData.arestas = arestas;
        m.userData.chave = chave;
        m.add(arestas);
      }
      return { chave, no, malhas, casa: no.position.clone(), giro: no.quaternion.clone(), direcao, cor, normal, selecionada, fantasma };
    });
    return { raiz, pecas, centro, tamanho: tudo.getSize(new THREE.Vector3()).length(), chao: tudo.min.y };
  }

  aplicar(e: EstadoCena) {
    if (!this.modelo) return;
    const raioX = e.raioX && e.destaque.size > 0;
    for (const p of this.modelo.pecas) {
      const destaque = e.destaque.has(p.chave);
      const fantasma = raioX && !destaque;
      p.no.visible = destaque || !e.ocultas.has(p.chave);
      p.no.position.copy(p.casa);
      p.no.quaternion.copy(p.giro);
      if (e.estercamento) this.estercar(p, e.estercamento);
      p.no.position.addScaledVector(p.direcao, e.explosao * 1.6);
      if (e.tampaAberta && p.chave === "tampa_pilhas") p.no.position.z += 0.06; // desliza 6 cm para trás
      for (const m of p.malhas) {
        m.material = destaque ? p.selecionada : fantasma ? p.fantasma : p.normal;
        m.userData.fantasma = fantasma;
        const arestas = m.userData.arestas as THREE.LineSegments;
        arestas.visible = e.arestas;
        arestas.material = fantasma ? this.linhaFantasma : this.linha;
      }
    }
    this.sujo = true;
  }

  // ---------- direção: gira mangas e rodas no pino-mestre, desloca a barra e gira o braço do servo ----------
  private noPai(no: THREE.Object3D, x: number, y: number, z: number) {
    return new THREE.Vector3(x, y, z).applyMatrix4(no.parent!.matrixWorld.clone().invert());
  }

  /** Gira a peça em torno do eixo vertical que passa por (x, z). */
  private girar(p: Peca, x: number, z: number, graus: number) {
    const base = this.noPai(p.no, x, 0, z);
    const eixo = this.noPai(p.no, x, 1, z).sub(base).normalize();
    const q = new THREE.Quaternion().setFromAxisAngle(eixo, THREE.MathUtils.degToRad(graus));
    p.no.position.copy(p.casa).sub(base).applyQuaternion(q).add(base);
    p.no.quaternion.copy(p.giro).premultiply(q);
  }

  private estercar(p: Peca, graus: number) {
    const a = THREE.MathUtils.degToRad(graus);
    const vx = BRACO[0] - PINO[0];
    const vy = BRACO[1] - PINO[1];
    const desvio = vx * Math.sin(a) + vy * Math.cos(a) - vy; // lateral da ponta do braço
    const lado = p.chave.match(/^(?:manga|roda_dianteira)_(esq|dir)/)?.[1];
    if (lado) this.girar(p, PINO[0], (lado === "esq" ? -1 : 1) * PINO[1], graus);
    else if (p.chave === "barra_direcao") p.no.position.add(this.noPai(p.no, 0, 0, -desvio).sub(this.noPai(p.no, 0, 0, 0)));
    else if (p.chave === "braco_servo") {
      const phi = Math.asin(THREE.MathUtils.clamp(desvio / (SERVO_X - BRACO[0]), -1, 1));
      this.girar(p, SERVO_X, 0, -THREE.MathUtils.radToDeg(phi));
    }
  }

  // ---------- câmera ----------
  vista(v: Vista) {
    if (!this.modelo) return;
    const { centro, tamanho } = this.modelo;
    const livre = Math.max(this.alvo.clientWidth - this.margens.esquerda, 1) / Math.max(this.alvo.clientHeight, 1);
    const distancia = (tamanho * 1.55) / Math.pow(Math.min(1, livre), 0.7);
    this.controles.target.copy(centro);
    this.camera.position.copy(centro).add(new THREE.Vector3(...VISTAS[v]).normalize().multiplyScalar(distancia));
    this.controles.update();
    this.sujo = true;
  }

  /** Faixas (px) cobertas pelo painel e pela ficha: o robô fica centralizado no espaço livre. */
  definirMargens(esquerda: number, direita: number, baixo: number) {
    this.margens = { esquerda, direita, baixo };
    this.redimensionar();
  }

  tema(escuro: boolean) {
    this.linha.color.set(escuro ? 0x02101a : 0x2b3138);
    this.linhaFantasma.color.set(escuro ? 0x9fc4dc : 0x2b3138);
    if (this.grade) {
      this.cena.remove(this.grade);
      this.grade.dispose();
    }
    this.grade = new THREE.GridHelper(600, 30, escuro ? 0x2a5a7a : 0xaebdc8, escuro ? 0x123850 : 0xd0dbe3);
    this.grade.position.y = this.modelo?.chao ?? 0;
    this.cena.add(this.grade);
    this.sujo = true;
  }

  private redimensionar() {
    const w = this.alvo.clientWidth;
    const h = this.alvo.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h;
    const { esquerda, direita, baixo } = this.margens;
    this.camera.setViewOffset(w, h, (direita - esquerda) / 2, baixo / 2, w, h);
    this.camera.updateProjectionMatrix();
    this.sujo = true;
  }

  private tocar = (e: PointerEvent) => {
    const inicio = this.toque;
    this.toque = null;
    if (!this.modelo || !inicio || Math.hypot(e.clientX - inicio[0], e.clientY - inicio[1]) > 6) return;
    const r = this.renderer.domElement.getBoundingClientRect();
    const ponto = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    const raio = new THREE.Raycaster();
    raio.setFromCamera(ponto, this.camera);
    const malhas = this.modelo.pecas.filter((p) => p.no.visible).flatMap((p) => p.malhas);
    const acertos = raio.intersectObjects(malhas, false);
    // com o raio-X ligado, a peça sólida tem prioridade sobre as translúcidas à frente dela
    const acerto = acertos.find((a) => !a.object.userData.fantasma) ?? acertos[0];
    this.aoTocar(acerto ? (acerto.object.userData.chave as string) : null);
  };

  destruir() {
    cancelAnimationFrame(this.quadro);
    this.pedido++;
    this.observador.disconnect();
    this.controles.dispose();
    for (const promessa of this.modelos.values()) {
      promessa.then(({ pecas }) => {
        for (const p of pecas) {
          for (const m of [p.normal, p.selecionada, p.fantasma]) m.dispose();
          for (const m of p.malhas) {
            m.geometry.dispose();
            (m.userData.arestas as THREE.LineSegments).geometry.dispose();
          }
        }
      }, () => {});
    }
    this.linha.dispose();
    this.linhaFantasma.dispose();
    this.grade?.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }
}
