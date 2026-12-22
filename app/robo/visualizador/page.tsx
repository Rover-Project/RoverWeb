import type { Metadata } from "next";
import { SidebarNav } from "@/components/SidebarNav";
import { SidebarShell } from "@/components/SidebarShell";
import { Visualizador } from "@/components/Visualizador";
import "./visualizador.css";

export const metadata: Metadata = {
  title: "Visualizador 3D",
  description: "Modelo 3D interativo do Rover, com a lista de componentes localizada no robô.",
};

export default function VisualizadorPage() {
  return (
    <main id="conteudo" className="viz-pagina">
      {/* no computador as abas do topo bastam; no celular, a gaveta do menu */}
      <SidebarShell>
        <SidebarNav currentFile="robo/visualizador" />
      </SidebarShell>
      <Visualizador />
    </main>
  );
}
