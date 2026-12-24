// Vista 3D: sala, objetos, Rover, rastro e feixe do Lidar.
import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { criarRover } from './rover3d.js';

const RASTRO = 6000;

export class Cena {
  constructor(tela, medidas, eventos) {
    this.tela = tela;
    this.medidas = medidas;
    this.eventos = eventos;
    this.renderizador = new THREE.WebGLRenderer({ canvas: tela, antialias: true });
    this.renderizador.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderizador.shadowMap.enabled = true;
    this.cena = new THREE.Scene();
    this.cena.background = new THREE.Color(matchMedia('(prefers-color-scheme: dark)').matches ? 0x1b2831 : 0xdde5eb);

    this.camera = new THREE.PerspectiveCamera(45, 1, .01, 100);
    this.camera.up.set(0, 0, 1);
    this.orbita = new OrbitControls(this.camera, tela);
    this.orbita.maxPolarAngle = Math.PI / 2 - .02;
    this.orbita.minDistance = .2;
    this.orbita.maxDistance = 40;

    this.cena.add(new THREE.HemisphereLight(0xffffff, 0x8a8f94, 1.9));
    this.sol = new THREE.DirectionalLight(0xffffff, 2.2);
    this.sol.castShadow = true;
    this.sol.shadow.mapSize.set(2048, 2048);
    this.sol.shadow.bias = -.0005;
    this.cena.add(this.sol, this.sol.target);

    this.sala = new THREE.Group();
    this.objetos = new THREE.Group();
    this.cena.add(this.sala, this.objetos);
    this.modelo = criarRover(medidas);
    this.rover = this.modelo.grupo;
    this.cena.add(this.rover);

    this.pontos = new Float32Array(RASTRO * 3);
    this.total = 0;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(this.pontos, 3));
    geo.setDrawRange(0, 0);
    this.rastro = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0xf57c14 }));
    this.rastro.frustumCulled = false;

    this.feixe = new THREE.Mesh(new THREE.BoxGeometry(1, .004, .004), new THREE.MeshBasicMaterial({ color: 0xe02828, transparent: true, opacity: .55 }));
    this.alvo = new THREE.Mesh(new THREE.SphereGeometry(.012, 12, 8), new THREE.MeshBasicMaterial({ color: 0xe02828 }));
    this.contorno = new THREE.BoxHelper(this.rover, 0xf57c14);
    this.contorno.visible = false;
    this.cena.add(this.rastro, this.feixe, this.alvo, this.contorno);

    this.pose = null;
    this.malhas = new Map();
    this.selecionado = null;
    this._ponteiro();
    new ResizeObserver(() => this._tamanho()).observe(tela.parentElement);
    this._tamanho();
    this.relogio = performance.now();
    this.renderizador.setAnimationLoop(t => this._quadro(t));
  }

  _tamanho() {
    const { clientWidth: l, clientHeight: a } = this.tela.parentElement;
    if (!l || !a) return;
    this.renderizador.setSize(l, a, false);
    this.camera.aspect = l / a;
    this.camera.updateProjectionMatrix();
    if (this.vista === 'cima') this.ver('cima');
  }

  // ---------- cenário ----------

  carregarSala(cenario) {
    this._esvaziar(this.sala);
    const [a, b] = cenario.tamanho;
    this.tamanho = [a, b];
    const piso = new THREE.Mesh(new THREE.PlaneGeometry(a, b),
      new THREE.MeshStandardMaterial({ map: this._texturaPiso(cenario), roughness: .95 }));
    piso.receiveShadow = true;
    this.sala.add(piso);
    const parede = new THREE.MeshStandardMaterial({ color: cenario.parede, roughness: .9 });
    // Paredes baixas, para não esconder a sala (na câmera do Rover elas têm 50 cm)
    for (const [c, l, x, y] of [[a + .08, .04, 0, b / 2 + .02], [a + .08, .04, 0, -b / 2 - .02], [.04, b, a / 2 + .02, 0], [.04, b, -a / 2 - .02, 0]]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(c, l, .14), parede);
      m.position.set(x, y, .07);
      m.receiveShadow = m.castShadow = true;
      this.sala.add(m);
    }
    const meia = Math.max(a, b) * .75;
    Object.assign(this.sol.shadow.camera, { left: -meia, right: meia, top: meia, bottom: -meia, near: .1, far: meia * 6 });
    this.sol.shadow.camera.updateProjectionMatrix();
    this.sol.position.set(meia * .8, meia * .55, meia * 2);
    this.pose = null;
    this.apagarRastro();
    this.ver(this.vista ?? 'livre');
  }

  _texturaPiso(cenario) {
    const [a, b] = cenario.tamanho;
    const e = Math.min(300, 3000 / Math.max(a, b));
    const tela = document.createElement('canvas');
    tela.width = Math.round(a * e); tela.height = Math.round(b * e);
    const c = tela.getContext('2d');
    c.fillStyle = cenario.piso;
    c.fillRect(0, 0, tela.width, tela.height);
    c.strokeStyle = '#ffffff1c';                       // quadriculado de 50 cm, só nesta vista
    c.lineWidth = 2;
    c.beginPath();
    for (let x = a / 2 % .5; x < a; x += .5) { c.moveTo(x * e, 0); c.lineTo(x * e, tela.height); }
    for (let y = b / 2 % .5; y < b; y += .5) { c.moveTo(0, y * e); c.lineTo(tela.width, y * e); }
    c.stroke();
    c.lineJoin = c.lineCap = 'round';
    for (const linha of cenario.linhas) {
      c.strokeStyle = linha.cor;
      c.lineWidth = linha.largura * e;
      c.beginPath();
      for (const [x, y] of linha.pontos) c.lineTo((x + a / 2) * e, (b / 2 - y) * e);
      if (linha.fechada) c.closePath();
      c.stroke();
    }
    const t = new THREE.CanvasTexture(tela);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  }

  carregarObjetos(lista) {
    this._esvaziar(this.objetos);
    this.malhas.clear();
    for (const o of lista) {
      const geo = o.tipo === 'caixa' ? new THREE.BoxGeometry(o.comprimento, o.largura, o.altura)
        : o.tipo === 'cilindro' ? new THREE.CylinderGeometry(o.raio, o.raio, o.altura, 40).rotateX(Math.PI / 2)
        : new THREE.SphereGeometry(o.raio, 32, 20);
      const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: o.cor, roughness: .7 }));
      m.position.set(o.x, o.y, o.tipo === 'bola' ? o.raio : o.altura / 2);
      m.rotation.z = THREE.MathUtils.degToRad(o.angulo ?? 0);
      m.castShadow = m.receiveShadow = true;
      m.userData.objeto = o.id;
      this.malhas.set(o.id, m);
      this.objetos.add(m);
    }
    this.selecionar(this.selecionado);
  }

  _esvaziar(grupo) {
    for (const m of [...grupo.children]) {
      grupo.remove(m);
      m.geometry.dispose();
      m.material.map?.dispose();
      m.material.dispose();
    }
  }

  // ---------- estado ----------

  atualizar(estado) {
    this.estado = estado;
    for (const [id, [x, y]] of Object.entries(estado.bolas)) {
      const m = this.malhas.get(Number(id));
      if (m && this.arrasto?.id !== Number(id)) m.position.set(x, y, m.position.z);
    }
    const n = this.total, p = this.pontos;
    const longe = n ? Math.hypot(p[n * 3 - 3] - estado.x, p[n * 3 - 2] - estado.y) : Infinity;
    if (longe > .3 && n) this.apagarRastro();          // foi reposicionado: começa outro rastro
    if (longe > .005 && this.total < RASTRO) {
      p.set([estado.x, estado.y, .003], this.total * 3);
      this.total++;
      this.rastro.geometry.setDrawRange(0, this.total);
      this.rastro.geometry.attributes.position.needsUpdate = true;
    }
  }

  apagarRastro() {
    this.total = 0;
    this.rastro.geometry.setDrawRange(0, 0);
  }

  _quadro(agora) {
    const dt = Math.min((agora - this.relogio) / 1000, .1);
    this.relogio = agora;
    const e = this.estado;
    if (e) {
      if (this.arrasto?.id !== 'rover') {
        // Suaviza entre um estado e outro (chegam 25 por segundo)
        const alvo = { x: e.x, y: e.y, theta: e.theta };
        if (!this.pose || Math.hypot(this.pose.x - e.x, this.pose.y - e.y) > .3) this.pose = alvo;
        const k = 1 - Math.exp(-dt * 25);
        for (const c of ['x', 'y', 'theta']) this.pose[c] += (alvo[c] - this.pose[c]) * k;
      }
      this.rover.position.set(this.pose.x, this.pose.y, 0);
      this.rover.rotation.z = this.pose.theta;
      this.modelo.atualizar(e, e.pausado ? 0 : dt * e.velocidade);

      const visivel = e.lidar !== null && this.arrasto?.id !== 'rover';
      this.feixe.visible = this.alvo.visible = visivel;
      if (visivel) {
        const d = e.lidar / 100, f = this.medidas.lidar_frente, z = this.medidas.lidar_altura + .004;
        const c = Math.cos(this.pose.theta), s = Math.sin(this.pose.theta);
        this.feixe.scale.x = Math.max(d, .001);
        this.feixe.position.set(this.pose.x + c * (f + d / 2), this.pose.y + s * (f + d / 2), z);
        this.feixe.rotation.z = this.pose.theta;
        this.alvo.position.set(this.pose.x + c * (f + d), this.pose.y + s * (f + d), z);
      }
      if (this.vista === 'seguir') {
        const c = Math.cos(this.pose.theta), s = Math.sin(this.pose.theta);
        this.camera.position.lerp(new THREE.Vector3(this.pose.x - c * .9, this.pose.y - s * .9, .6), 1 - Math.exp(-dt * 5));
        this.orbita.target.set(this.pose.x + c * .2, this.pose.y + s * .2, .05);
      } else if (this.vista === 'perto') {
        const destino = new THREE.Vector3(this.pose.x, this.pose.y, .06);
        this.camera.position.add(destino.clone().sub(this.orbita.target));
        this.orbita.target.copy(destino);
      }
    }
    if (this.contorno.visible) this.contorno.update();
    this.orbita.update();
    this.renderizador.render(this.cena, this.camera);
  }

  // ---------- pontos de vista ----------

  ver(vista) {
    this.vista = vista;
    const [a, b] = this.tamanho ?? [4, 4];
    const meio = Math.tan(THREE.MathUtils.degToRad(22.5));
    this.orbita.enableRotate = vista !== 'cima';
    this.orbita.enabled = vista !== 'seguir';
    if (vista === 'cima') {
      const altura = Math.max((b + .3) / 2 / meio, (a + .3) / 2 / meio / this.camera.aspect) * 1.12;
      this.orbita.target.set(0, 0, 0);
      this.camera.position.set(0, -.001, altura);
    } else if (vista === 'livre') {
      const d = Math.max(b * 1.1, a * 1.15 / this.camera.aspect);
      this.orbita.target.set(0, -b * .04, 0);
      this.camera.position.set(-a * .12, -d * .82, d * .82);
    } else if (vista === 'perto') {
      const p = this.pose ?? { x: 0, y: 0, theta: 0 };
      const ang = p.theta + .7;
      this.orbita.target.set(p.x, p.y, .06);
      this.camera.position.set(p.x + Math.cos(ang) * .42, p.y + Math.sin(ang) * .42, .32);
    }
    this.orbita.update();
  }

  // ---------- seleção e arrasto ----------

  selecionar(id) {
    this.selecionado = id;
    const malha = this.malhas.get(id);
    this.contorno.visible = Boolean(malha);
    if (malha) this.contorno.setFromObject(malha);
  }

  _acertar(evento) {
    const r = this.tela.getBoundingClientRect();
    const raio = new THREE.Raycaster();
    raio.setFromCamera(new THREE.Vector2((evento.clientX - r.left) / r.width * 2 - 1, 1 - (evento.clientY - r.top) / r.height * 2), this.camera);
    const chao = raio.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 0, 1), 0), new THREE.Vector3());
    const [acerto] = raio.intersectObjects([this.rover, this.objetos], true);
    let componente = null, id = null;
    for (let o = acerto?.object; o; o = o.parent) {
      componente ??= o.userData.componente ?? null;
      if (o === this.rover) id = 'rover';
      if (o.userData.objeto) id = o.userData.objeto;
    }
    return { id, componente, chao };
  }

  _ponteiro() {
    const t = this.tela;
    // Na fase de captura, para decidir antes do OrbitControls
    t.addEventListener('pointerdown', ev => {
      if (ev.button !== 0) return;
      const { id, componente, chao } = this._acertar(ev);
      this.inicioClique = [ev.clientX, ev.clientY];
      if (id === null || !chao) return;
      ev.stopImmediatePropagation();
      t.setPointerCapture(ev.pointerId);
      const base = id === 'rover' ? this.rover.position : this.malhas.get(id).position;
      this.arrasto = { id, componente, dx: base.x - chao.x, dy: base.y - chao.y, moveu: false, livre: this.eventos.podeMover(id) };
    }, true);
    t.addEventListener('pointermove', ev => {
      const a = this.arrasto;
      if (!a) return;
      if (!a.moveu && Math.hypot(ev.clientX - this.inicioClique[0], ev.clientY - this.inicioClique[1]) < 5) return;
      a.moveu = true;
      const { chao } = this._acertar(ev);
      if (!chao || !a.livre) return;
      const limitar = (v, m) => Math.max(-m / 2, Math.min(m / 2, v));
      a.x = limitar(chao.x + a.dx, this.tamanho[0]);
      a.y = limitar(chao.y + a.dy, this.tamanho[1]);
      if (a.id === 'rover') Object.assign(this.pose, { x: a.x, y: a.y });
      else this.malhas.get(a.id)?.position.setX(a.x).setY(a.y);
    });
    const soltar = ev => {
      const a = this.arrasto;
      this.arrasto = null;
      if (a?.moveu) {
        if (a.x !== undefined) this.eventos.mover(a.id, a.x, a.y);
      } else if (a && ev.type === 'pointerup') this.eventos.clicar(a.id, a.componente);
      else if (!a && ev.button === 0 && this.inicioClique && Math.hypot(ev.clientX - this.inicioClique[0], ev.clientY - this.inicioClique[1]) < 5) this.eventos.clicar(null, null);
    };
    t.addEventListener('pointerup', soltar);
    t.addEventListener('pointercancel', soltar);
  }
}
