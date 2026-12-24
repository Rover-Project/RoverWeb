# Simulador do Rover

Rover virtual no navegador, para programar com a RoverLib sem o robô.

```bash
python simulador                  # na raiz do repositório
python simulador meu_projeto
```

Requer a [RoverLib](https://github.com/Rover-Project/RoverLib) instalada ou clonada ao lado deste repositório. O guia de uso está na página **Simulador** da [documentação](https://github.com/Rover-Project/roverlib_docs/blob/main/content/simulador.md).

| Pasta ou arquivo | Conteúdo |
|---|---|
| `rover.json` | medidas do Rover simulado (várias são estimativas: corrija com as do seu) |
| `rover_sim/mundo.py`, `geometria.py` | física, colisões e sensores |
| `rover_sim/camera.py` | imagem da câmera |
| `rover_sim/dispositivos.py` | componentes simulados que entram no lugar dos drivers da RoverLib |
| `rover_sim/executar.py`, `ligacao.py`, `programa.py`, `protocolo.py` | execução do programa do aluno em outro processo |
| `rover_sim/servidor.py` | servidor local da página |
| `web/` | página: editor, vista 3D e modelo do Rover (`rover3d.js`) |
| `cenarios/` | um arquivo JSON por cenário; os novos aparecem na lista |
| `modelo/` | projeto de exemplo, copiado para `projeto/` na primeira vez |

`web/vendor/` contém o [Three.js](https://threejs.org) 0.188.0 (licença MIT), para funcionar sem internet.
