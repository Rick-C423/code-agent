/* 前端 API 封装：统一处理 fetch、JSON 解析和后端错误消息。 */

(function () {
  // 前端 API 封装：统一处理 fetch、JSON 解析和后端错误消息。
  async function requestJson(url, options = {}) {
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
    return data;
  }

  // 统一暴露页面需要调用的后端接口，页面脚本只依赖 window.api。
  window.api = {
    health: () => requestJson("/health"),
    listRepos: () => requestJson("/repo"),
    analyzeWorkflow: (payload) =>
      requestJson("/repo/analyze-workflow", { method: "POST", body: JSON.stringify(payload) }),
    createAnalyzeJob: (payload) =>
      requestJson("/repo/analyze-workflow/jobs", { method: "POST", body: JSON.stringify(payload) }),
    job: (jobId) => requestJson(`/repo/analyze-workflow/jobs/${encodeURIComponent(jobId)}`),
    artifacts: (repoId) => requestJson(`/repo/${encodeURIComponent(repoId)}/artifacts`),
    workflowRun: (repoId, runId) =>
      requestJson(`/repo/${encodeURIComponent(repoId)}/workflow-runs/${encodeURIComponent(runId)}`),
    structure: (repoId) => requestJson(`/repo/${encodeURIComponent(repoId)}/structure`),
    codeMap: (repoId) => requestJson(`/repo/${encodeURIComponent(repoId)}/code-map`),
    projectLogic: (repoId) => requestJson(`/repo/${encodeURIComponent(repoId)}/project-logic`),
    chat: (payload) => requestJson("/chat", { method: "POST", body: JSON.stringify(payload) }),
    report: (payload) => requestJson("/report/generate", { method: "POST", body: JSON.stringify(payload) }),
    config: () => requestJson("/config"),
    saveConfig: (payload) => requestJson("/config", { method: "PUT", body: JSON.stringify(payload) }),
    validateConfig: (payload) =>
      requestJson("/config/validate", { method: "POST", body: JSON.stringify(payload) }),
    workflowConfig: () => requestJson("/config/workflow"),
    saveWorkflowConfig: (payload) =>
      requestJson("/config/workflow", { method: "PUT", body: JSON.stringify(payload) }),
    llmTraces: (limit = 50) => requestJson(`/traces/llm?limit=${limit}`),
  };
})();
