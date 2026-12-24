# RoverWeb

Simulador e visualizador 3D do Rover, do Projeto ROVER (UFPI). O visualizador está em <https://roverweb-hazel.vercel.app>.

| Parte | Pasta | Onde roda |
|---|---|---|
| Visualizador 3D | `app/`, `components/`, `lib/`, `public/modelos/` | site estático (Next.js), publicado na Vercel |
| Simulador | `simulador/` | servidor Python no computador do usuário |

O simulador executa o programa do aluno com a RoverLib de verdade, em um processo Python local. Por isso ele não vai para a Vercel (`.vercelignore`).

## Visualizador

Requer Node.js 20 ou mais recente.

```bash
npm install
npm run dev          # http://localhost:3000
npm run typecheck
npm run build        # site estático em out/
```

Na Vercel, importe o repositório com as opções padrão. Os endereços dos outros sites do ecossistema ficam em `lib/site.ts`.

Os oito `.glb` em `public/modelos/` são as montagens (SLAM ou modular, 4×4 ou com direção, mesa de 180 ou 220 mm). Para atualizar o robô, substitua-os mantendo os nomes; peças novas ganham título e grupo em `lib/visualizador/pecas.ts`.

A lista de componentes (`content/componentes.json` e os desenhos em `public/assets/componentes/`) é gerada da planilha `lista_componentes.xlsx`, que não é versionada: `npm run componentes`.

O `RoverLib-Docs` embarca uma cópia do visualizador. A versão principal é a daqui; depois de mudá-la, rode `npm run sync:visualizador` lá.

## Simulador

```bash
pip install ../RoverLib
python simulador                 # projeto de exemplo
python simulador meu_projeto     # criado com `rover new`
python -m pytest simulador/tests
```

Veja [`simulador/README.md`](simulador/README.md).
