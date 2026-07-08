export type RepoListItem = {
  repo_id: string;
  name: string;
  source: string;
  path: string;
  analyzed_at: string;
};

export type AnalyzePayload = {
  repo_url?: string | null;
  local_path?: string | null;
};

export type RuntimeConfig = Record<string, unknown>;
export type AnyRecord = Record<string, any>;

async function requestJson<T>(url: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json; charset=utf-8" },
    ...options,
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const message = data?.detail || response.statusText;
    throw new Error(Array.isArray(message) ? message.map((item) => item.msg).join("; ") : message);
  }
  return data as T;
}

export const api = {
  health: () => requestJson<AnyRecord>("/health"),
  listRepos: () => requestJson<RepoListItem[]>("/repo"),
  analyzeWorkflow: (payload: AnalyzePayload) =>
    requestJson<AnyRecord>("/repo/analyze-workflow", { method: "POST", body: JSON.stringify(payload) }),
  createAnalyzeJob: (payload: AnalyzePayload) =>
    requestJson<AnyRecord>("/repo/analyze-workflow/jobs", { method: "POST", body: JSON.stringify(payload) }),
  job: (jobId: string) => requestJson<AnyRecord>(`/repo/analyze-workflow/jobs/${encodeURIComponent(jobId)}`),
  artifacts: (repoId: string) => requestJson<AnyRecord>(`/repo/${encodeURIComponent(repoId)}/artifacts`),
  workflowRun: (repoId: string, runId: string) =>
    requestJson<AnyRecord>(`/repo/${encodeURIComponent(repoId)}/workflow-runs/${encodeURIComponent(runId)}`),
  structure: (repoId: string) => requestJson<AnyRecord>(`/repo/${encodeURIComponent(repoId)}/structure`),
  codeMap: (repoId: string) => requestJson<AnyRecord>(`/repo/${encodeURIComponent(repoId)}/code-map`),
  projectLogic: (repoId: string) => requestJson<AnyRecord>(`/repo/${encodeURIComponent(repoId)}/project-logic`),
  chat: (payload: AnyRecord) => requestJson<AnyRecord>("/chat", { method: "POST", body: JSON.stringify(payload) }),
  report: (payload: AnyRecord) =>
    requestJson<AnyRecord>("/report/generate", { method: "POST", body: JSON.stringify(payload) }),
  config: () => requestJson<RuntimeConfig>("/config"),
  saveConfig: (payload: AnyRecord) => requestJson<AnyRecord>("/config", { method: "PUT", body: JSON.stringify(payload) }),
  validateConfig: (payload: AnyRecord) =>
    requestJson<AnyRecord>("/config/validate", { method: "POST", body: JSON.stringify(payload) }),
  workflowConfig: () => requestJson<AnyRecord>("/config/workflow"),
  saveWorkflowConfig: (payload: AnyRecord) =>
    requestJson<AnyRecord>("/config/workflow", { method: "PUT", body: JSON.stringify(payload) }),
  llmTraces: (limit = 50) => requestJson<AnyRecord>(`/traces/llm?limit=${limit}`),
};
