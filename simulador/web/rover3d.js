// Modelo 3D do Rover atual e a ficha de cada componente.
// Eixos: x para a frente, y para a esquerda, z para cima. Medidas em metros.
import * as THREE from 'three';

export const COMPONENTES = {
  pi: { nome: 'Raspberry Pi 5', texto: 'O computador do Rover: executa o seu programa em Python e conversa com todos os outros componentes.',
        ligacao: 'GPIO, I²C, UART e câmera CSI', codigo: 'from roverlib import Rover\nrover = Rover.from_config("config.yaml")' },
  l298n: { nome: 'Ponte-H L298N', texto: 'Recebe os sinais fracos da Raspberry Pi e entrega a corrente da bateria aos motores, nos dois sentidos.',
        ligacao: 'Direito: GPIO 17 e 26. Esquerdo: GPIO 25 e 16 (PWM)', codigo: 'rover.move.forward(50)' },
  motores: { nome: 'Motores DC e rodas', texto: 'Dois motores, um para cada lado. Para girar, os lados andam em sentidos opostos. Não há encoder: ninguém confere se a roda girou o esperado.',
        ligacao: 'Saídas da L298N', codigo: 'rover.move.move(speed_right=40, speed_left=60)' },
  camera: { nome: 'Câmera Arducam IMX519', texto: 'Câmera de 16 MP com autofoco, na ponta do pan-tilt.',
        ligacao: 'Cabo CSI', codigo: 'frame = rover.camera.get_frame()' },
  pantilt: { nome: 'Pan-tilt (2 servos)', texto: 'O servo de baixo (PAN) é de rotação contínua: recebe velocidade, e o ângulo é estimado. O de cima (TILT) vai direto ao ângulo pedido.',
        ligacao: 'PCA9685: canal 0 (PAN) e canal 1 (TILT)', codigo: 'rover.pan_tilt.pan_to(30)\nrover.pan_tilt.tilt_to(70)' },
  lidar: { nome: 'Lidar TF-Luna', texto: 'Mede a distância do que está bem à frente, até 8 m, com um feixe de cerca de 2°. Não enxerga o que está ao lado.',
        ligacao: 'UART /dev/ttyAMA0, 115200 baud', codigo: 'if rover.lidar.is_obstacle(30):\n    rover.move.stop()' },
  imu: { nome: 'Giroscópio MPU6050', texto: 'Informa quanto o Rover girou. Com ele, dá para corrigir giros e andar em linha reta.',
        ligacao: 'I²C, endereço 0x68', codigo: 'rover.imu.reset_yaw()\nrover.imu.get_yaw()   # graus, direita positiva' },
  pca: { nome: 'Placa de servos PCA9685', texto: 'Gera os sinais dos servos, para a Raspberry Pi não precisar fazer isso.',
        ligacao: 'I²C, endereço 0x40', codigo: '# usada por rover.pan_tilt' },
  bateria: { nome: 'Bateria', texto: 'Alimenta os motores pela ponte-H. A velocidade real cai conforme ela descarrega, o que o simulador não imita.',
        ligacao: 'Entrada de energia da L298N', codigo: '' },
};

const material = (cor, extra = {}) => new THREE.MeshStandardMaterial({ color: cor, roughness: .65, ...extra });

export function criarRover(medidas) {
  const rover = new THREE.Group();
  const partes = {};
  const parte = (id, pai = rover) => {
    const g = new THREE.Group();
    g.userData.componente = id;
    (partes[id] ??= []).push(g);
    pai.add(g);
    return g;
  };
  const caixa = (pai, [c, l, a], [x, y, z], cor, extra) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(c, l, a), material(cor, extra));
    m.position.set(x, y, z);
    m.castShadow = m.receiveShadow = true;
    pai.add(m);
    return m;
  };
  // Cilindro deitado no eixo pedido
  const cilindro = (pai, raio, comp, [x, y, z], cor, eixo = 'z', extra) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(raio, raio, comp, 28), material(cor, extra));
    if (eixo === 'z') m.rotation.x = Math.PI / 2;
    if (eixo === 'x') m.rotation.z = Math.PI / 2;
    m.position.set(x, y, z);
    m.castShadow = true;
    pai.add(m);
    return m;
  };

  // Chassi branco, com abas laterais
  const branco = 0xf1f1ec, preto = 0x1b1d1f;
  const C = medidas.comprimento, L = medidas.largura, R = medidas.raio_roda;
  caixa(rover, [C - .01, L - .085, .008], [0, 0, .044], branco);
  for (const s of [1, -1]) caixa(rover, [C - .03, .006, .018], [0, s * (L / 2 - .043), .053], branco);
  caixa(rover, [.008, L - .085, .022], [C / 2 - .009, 0, .038], branco);

  // Rodas: quatro, duas por lado
  const rodas = { esquerdo: [], direito: [] };
  for (const [lado, s] of [['esquerdo', 1], ['direito', -1]]) {
    for (const x of [C / 2 - R - .004, -(C / 2 - R - .004)]) {
      const g = parte('motores');
      if (x < 0) caixa(g, [.022, .040, .020], [x, s * (L / 2 - .058), .032], 0xe3c33a);   // motor com redução
      const roda = new THREE.Group();
      roda.position.set(x, s * (L / 2 - .016), R);
      cilindro(roda, R, .030, [0, 0, 0], preto, 'y', { roughness: .95 });
      cilindro(roda, R * .55, .032, [0, 0, 0], 0x3a3d40, 'y');
      for (let i = 0; i < 18; i++) {                                           // garras do pneu
        const a = i / 18 * Math.PI * 2;
        caixa(roda, [.004, .030, .003], [Math.sin(a) * R, 0, Math.cos(a) * R], 0x2a2c2e).rotation.y = a;
      }
      for (let i = 0; i < 3; i++) caixa(roda, [R, .034, .005], [0, 0, 0], 0x8a8f94).rotation.y = i / 3 * Math.PI;
      g.add(roda);
      rodas[lado].push(roda);
    }
  }

  // Bateria, sob a tampa traseira
  const bat = parte('bateria');
  caixa(bat, [.075, .044, .020], [-.030, 0, .029], 0x24282b);
  caixa(bat, [.076, .012, .021], [-.030, 0, .029], 0x2f6fb0);

  // Raspberry Pi 5 na caixa vermelha e branca
  const pi = parte('pi');
  caixa(pi, [.092, .064, .018], [-.040, 0, .059], 0xc51a3a);
  caixa(pi, [.094, .066, .010], [-.040, 0, .073], 0xf6f6f4);
  caixa(pi, [.050, .034, .001], [-.040, 0, .0785], 0x55595c);                  // grade do ventilador
  for (const [y, l] of [[-.021, .015], [0, .015], [.021, .015]]) caixa(pi, [.004, l, .013], [-.0865, y, .060], 0xb9bfc4, { metalness: .7, roughness: .35 });

  // L298N: placa vermelha, dissipador e bornes azuis
  const ponte = parte('l298n');
  caixa(ponte, [.034, .034, .002], [-.106, 0, .050], 0xb3202a);
  for (let i = -2; i <= 2; i++) caixa(ponte, [.012, .0025, .020], [-.110, i * .0045, .061], preto);
  caixa(ponte, [.008, .026, .009], [-.094, 0, .055], 0x2563b8);

  // PCA9685 e MPU6050, no mesmo barramento I²C
  const pca = parte('pca');
  caixa(pca, [.030, .050, .002], [.029, .010, .050], 0x1c4f9c);
  for (let i = 0; i < 8; i++) caixa(pca, [.008, .0035, .008], [.036, -.010 + i * .0056, .055], i % 3 ? preto : 0xe0b23a);
  const imu = parte('imu');
  caixa(imu, [.018, .015, .002], [.030, -.036, .050], 0x2a63c4);
  caixa(imu, [.005, .005, .002], [.030, -.036, .052], preto);

  // TF-Luna na frente
  const lz = medidas.lidar_altura, lx = medidas.lidar_frente;
  const lidar = parte('lidar');
  caixa(lidar, [.014, .036, .022], [lx - .008, 0, lz + .004], preto);
  for (const y of [-.0095, .0095]) cilindro(lidar, .0068, .003, [lx - .001, y, lz + .004], 0x7a1420, 'x', { roughness: .15, metalness: .3 });

  // Pan-tilt com a câmera
  const cx = medidas.camera_frente, cz = medidas.camera_altura;
  const base = parte('pantilt');
  caixa(base, [.024, .024, .040], [cx - .030, 0, .068], 0x23272a);
  const pan = new THREE.Group();
  pan.position.set(cx - .030, 0, .090);
  rover.add(pan);
  const suporte = parte('pantilt', pan);
  cilindro(suporte, .014, .006, [0, 0, .002], branco);
  caixa(suporte, [.024, .013, .024], [0, -.018, .040], 0x23272a);
  caixa(suporte, [.018, .004, .062], [0, .022, .034], 0x33383c);
  caixa(suporte, [.018, .048, .004], [0, 0, .006], 0x33383c);
  const tilt = new THREE.Group();
  tilt.position.set(0, 0, cz - .090);
  pan.add(tilt);
  const camera = parte('camera', tilt);
  caixa(camera, [.008, .040, .048], [.014, 0, 0], preto);
  caixa(camera, [.003, .026, .026], [.019, 0, 0], 0x174d2c);
  cilindro(camera, .009, .012, [.024, 0, 0], 0x111315, 'x');
  cilindro(camera, .006, .001, [.0305, 0, 0], 0x27455e, 'x', { roughness: .05, metalness: .5 });
  const aro = new THREE.Mesh(new THREE.TorusGeometry(.0092, .0011, 8, 28), material(0xf57c14));
  aro.rotation.y = Math.PI / 2;
  aro.position.x = .030;
  camera.add(aro);

  // Fios
  const fio = (cor, ...pontos) => {
    const curva = new THREE.CatmullRomCurve3(pontos.map(p => new THREE.Vector3(...p)));
    const m = new THREE.Mesh(new THREE.TubeGeometry(curva, 24, .0012, 6), material(cor));
    m.castShadow = true;
    rover.add(m);
  };
  [0xd43c3c, 0x3a9a4c, 0x3a62c4, 0x8a4bb8].forEach((cor, i) => {
    const y = .012 + i * .004;
    fio(cor, [-.010, y, .078], [.004, y + .006, .112 + i * .004], [.024, y, .098 + i * .003], [.024, y, .056]);
  });
  fio(0xe0b23a, [-.080, .026, .066], [-.098, .034, .080], [-.094, .012, .060]);
  fio(0x3a9a4c, [-.080, -.026, .066], [-.098, -.034, .080], [-.094, -.012, .060]);
  fio(0xd8d8d8, [.030, -.036, .053], [.040, -.024, .066], [.036, -.008, .058]);
  fio(0xc9c9c4, [0, -.018, .070], [.050, -.034, .062], [lx - .014, -.010, lz + .006]);

  // O giro da câmera real é em torno dos eixos; positivo = direita e para cima
  const atualizar = (estado, dt) => {
    pan.rotation.z = -THREE.MathUtils.degToRad(estado.pan);
    tilt.rotation.y = -THREE.MathUtils.degToRad(estado.tilt - 90);
    for (const lado of ['esquerdo', 'direito']) for (const r of rodas[lado]) r.rotation.y += estado.roda[lado] * dt / R;
  };

  let destacado = null;
  const destacar = id => {
    if (id === destacado) return;
    for (const [nome, grupos] of Object.entries(partes)) for (const g of grupos) g.traverse(o => {
      if (!o.isMesh) return;
      o.material.emissive.setHex(nome === id ? 0xf57c14 : 0);
      o.material.emissiveIntensity = .45;
    });
    destacado = id;
  };
  return { grupo: rover, camera: tilt, atualizar, destacar };
}
