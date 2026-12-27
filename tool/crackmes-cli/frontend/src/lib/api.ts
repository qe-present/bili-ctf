export interface Crackme {
  id: string;
  name: string;
  url: string;
  author: string;
  language: string;
  arch: string;
  difficulty: string;
  quality: string;
  platform: string;
  size: string;
  date: string;
  downloads: number | null;
  writeups: number | null;
  comments: number | null;
  description: string;
  labels: string[];
}

export interface SearchResponse {
  items: Crackme[];
  count: number;
}

export interface DownloadResponse {
  crackme: Crackme;
  archive: string;
  directory: string;
  readme: string | null;
  files: string[];
  skipped: string[];
}

export interface AppConfig {
  download_dir: string;
  category: string;
}

export interface DirectorySelection {
  path: string | null;
  cancelled: boolean;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.error ?? `请求失败 (${response.status})`);
  }
  return data as T;
}

export function searchCrackmes(params: URLSearchParams) {
  return request<SearchResponse>(`/api/search?${params.toString()}`);
}

export function getCrackme(id: string) {
  return request<Crackme>(`/api/crackmes/${id}`);
}

export function getConfig() {
  return request<AppConfig>("/api/config");
}

export function saveSettings(output: string, category: string) {
  return request<AppConfig>("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ output, category }),
  });
}

export function selectDirectory() {
  return request<DirectorySelection>("/api/select-directory", { method: "POST" });
}

export function downloadCrackme(id: string, category: string, output: string) {
  return request<DownloadResponse>("/api/download", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id, category, output }),
  });
}
