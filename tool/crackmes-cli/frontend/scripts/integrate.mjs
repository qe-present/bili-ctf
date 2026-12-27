import { copyFileSync, cpSync, existsSync, mkdirSync, readdirSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const distDir = resolve(frontendDir, "dist");
const backendDir = resolve(frontendDir, "../src/crackmes_web");
const indexFile = resolve(distDir, "index.html");

if (!existsSync(indexFile)) {
  throw new Error("Vite build output is missing dist/index.html");
}

const templatesDir = resolve(backendDir, "templates");
const staticDir = resolve(backendDir, "static");
mkdirSync(templatesDir, { recursive: true });
mkdirSync(staticDir, { recursive: true });
copyFileSync(indexFile, resolve(templatesDir, "index.html"));

for (const entry of readdirSync(distDir)) {
  if (entry === "index.html") continue;
  const destination = resolve(staticDir, entry);
  rmSync(destination, { recursive: true, force: true });
  cpSync(resolve(distDir, entry), destination, { recursive: true });
}

console.log("Flask templates/index.html and static assets updated.");
