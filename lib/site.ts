/** Dados gerais do site. */
const docs = "https://roverlibdocs.vercel.app";

export const site = {
  name: "RoverWeb",
  description: "Visualizador 3D interativo do Rover, com a lista de componentes localizada no robô.",
  repo: "https://github.com/Rover-Project/RoverWeb",
  /** Outros sites do ecossistema. */
  docs,
  boot: "https://roverboot.vercel.app",
  /** Página com a lista completa de componentes. */
  listaComponentes: `${docs}/robo/componentes/`,
};

/** Prefixo do site quando publicado em subpasta. */
export const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export function withBase(path: string): string {
  if (!path.startsWith("/")) return path;
  return `${basePath}${path}`;
}
