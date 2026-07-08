import { defineStore } from "pinia";

import { api, type AnyRecord, type RepoListItem } from "@/api/client";

const defaultLocalPath = "C:\\code\\PythonProject\\code-agent";

export const useAppStore = defineStore("app", {
  state: () => ({
    lang: "zh-CN",
    sourceMode: "local" as "local" | "github",
    repoInput: defaultLocalPath,
    repos: [] as RepoListItem[],
    repoId: "",
    activeRepoLabel: "未选择仓库",
    health: null as AnyRecord | null,
    overview: null as AnyRecord | null,
    structure: null as AnyRecord | null,
    codeMap: null as AnyRecord | null,
    projectLogic: null as AnyRecord | null,
    traces: [] as AnyRecord[],
    currentJob: null as AnyRecord | null,
    loading: false,
    error: "",
  }),
  getters: {
    selectedRepo(state) {
      return state.repos.find((item) => item.repo_id === state.repoId) || null;
    },
  },
  actions: {
    setError(error: unknown) {
      this.error = error instanceof Error ? error.message : String(error);
    },
    async loadHealth() {
      this.health = await api.health();
    },
    async loadRepos() {
      this.repos = await api.listRepos();
    },
    async selectRepo(repoId: string) {
      this.repoId = repoId;
      const repo = this.repos.find((item) => item.repo_id === repoId);
      this.activeRepoLabel = repo ? `当前仓库：${repo.repo_id}` : "未选择仓库";
      this.overview = null;
      this.structure = null;
      this.codeMap = null;
      this.projectLogic = null;
      if (repoId) void this.loadOverview();
    },
    async analyze() {
      const payload =
        this.sourceMode === "local" ? { local_path: this.repoInput, repo_url: null } : { repo_url: this.repoInput, local_path: null };
      this.currentJob = await api.createAnalyzeJob(payload);
      if (this.currentJob?.repo_id) {
        this.repoId = this.currentJob.repo_id;
      }
    },
    async loadOverview() {
      if (!this.repoId) return;
      try {
        const artifactResponse = await api.artifacts(this.repoId);
        this.overview = artifactResponse;
      } catch {
        this.overview = null;
      }
    },
    async loadStructure() {
      if (!this.repoId) return;
      this.structure = await api.structure(this.repoId);
    },
    async loadCodeMap() {
      if (!this.repoId) return;
      this.codeMap = await api.codeMap(this.repoId);
    },
    async loadProjectLogic() {
      if (!this.repoId) return;
      this.projectLogic = await api.projectLogic(this.repoId);
    },
    async loadTraces() {
      const payload = await api.llmTraces();
      this.traces = payload.traces || [];
    },
  },
});
