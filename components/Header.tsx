"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useTheme } from "next-themes";
import { site, withBase } from "@/lib/site";
import { GitHubIcon, MoonIcon, SunIcon } from "./icons";

function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const dark = mounted && resolvedTheme === "dark";
  const rotulo = dark ? "Usar tema claro" : "Usar tema escuro";
  return (
    <button type="button" className="header-btn" onClick={() => setTheme(dark ? "light" : "dark")} aria-label={rotulo} title={rotulo}>
      {dark ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}

export function Header() {
  return (
    <header className="site-header">
      <div className="header-bar">
        <Link href="/" className="brand">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={withBase("/assets/logo-Rover.png")} alt="" width={38} height={38} />
          RoverWeb <small>visualizador 3D</small>
        </Link>
        <div className="header-spacer" />
        <a className="header-btn" href={site.docs}>Documentação</a>
        <a className="header-btn eco" href={site.boot}>RoverBoot</a>
        <ThemeToggle />
        <a className="header-btn gh" href={site.repo} target="_blank" rel="noopener noreferrer">
          <GitHubIcon />
          <span className="label">GitHub</span>
        </a>
      </div>
    </header>
  );
}
