/** Dados gerais do site. */
const docs = (process.env.NEXT_PUBLIC_DOCS_URL ?? "").replace(/\/+$/, "");

export const site = {
  name: "RoverWeb",
  description: "Visualizador 3D interativo do Rover, com a lista de componentes localizada no robô.",
  repo: "https://github.com/Rover-Project/RoverWeb",
  /** Site da documentação (roverlib_docs), quando configurado. */
  docs: docs || null,
  /** Página com a lista completa de componentes. */
  listaComponentes: docs ? `${docs}/robo/componentes/` : null,
};

/** Prefixo do site quando publicado em subpasta. */
export const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export function withBase(path: string): string {
  if (!path.startsWith("/")) return path;
  return `${basePath}${path}`;
}
