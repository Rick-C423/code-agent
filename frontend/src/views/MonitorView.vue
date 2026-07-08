<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import { api } from "@/api/client";
import { useAppStore } from "@/stores/app";

const store = useAppStore();
const jobDetail = ref<any>(null);
const loading = ref(false);

const traceMeta: Record<string, { actor: string; purpose: string }> = {
  chat_answer: { actor: "问答 Agent", purpose: "生成仓库问答回复" },
  code_map_classification: { actor: "Code Map 服务", purpose: "文件模块分类" },
  project_logic_understanding: { actor: "Project Logic 服务", purpose: "理解项目运行逻辑" },
  config_validation: { actor: "配置中心", purpose: "验证 LLM 配置" },
  embedding_validation: { actor: "配置中心", purpose: "验证 Embedding 配置" },
  embedding: { actor: "Embedding 服务", purpose: "生成向量" },
};

function metaOf(trace: any) {
  return traceMeta[trace.type] || { actor: trace.provider || "系统", purpose: trace.task_type || trace.type || "模型调用" };
}

function textLength(value: unknown): number {
  if (!value) return 0;
  if (typeof value === "string") return value.length;
  return JSON.stringify(value).length;
}

function estimateTokens(value: unknown) {
  return Math.ceil(textLength(value) / 4);
}

function tokenUsage(trace: any) {
  const usage = trace.token_usage || trace.response?.usage || {};
  const exactTotal = usage.total_tokens ?? usage.totalTokens;
  const exactInput = usage.prompt_tokens ?? usage.input_tokens ?? usage.promptTokens ?? usage.inputTokens;
  const exactOutput = usage.completion_tokens ?? usage.output_tokens ?? usage.completionTokens ?? usage.outputTokens;
  const estimatedInput = estimateTokens(trace.messages || trace.request);
  const estimatedOutput = estimateTokens(trace.response?.content || trace.response || trace.error);
  return {
    input: exactInput ?? estimatedInput,
    output: exactOutput ?? estimatedOutput,
    total: exactTotal ?? (exactInput && exactOutput ? exactInput + exactOutput : estimatedInput + estimatedOutput),
    exact: Boolean(exactTotal || exactInput || exactOutput),
  };
}

const traceRows = computed<any[]>(() =>
  store.traces.map((trace) => {
    const usage = tokenUsage(trace);
    const meta = metaOf(trace);
    return {
      ...trace,
      actor: meta.actor,
      purpose: meta.purpose,
      inputTokens: usage.input,
      outputTokens: usage.output,
      totalTokens: usage.total,
      tokenMode: usage.exact ? "真实" : "估算",
    };
  }),
);

const monitorStats = computed(() => {
  const rows = traceRows.value;
  const totalTokens = rows.reduce((sum, row) => sum + (Number(row.totalTokens) || 0), 0);
  const totalLatency = rows.reduce((sum, row) => sum + (Number(row.latency_ms) || 0), 0);
  const failed = rows.filter((row) => row.status !== "ok").length;
  return [
    { label: "Trace 调用", value: rows.length },
    { label: "Token 消耗", value: totalTokens.toLocaleString() },
    { label: "失败调用", value: failed },
    { label: "平均耗时", value: rows.length ? `${Math.round(totalLatency / rows.length)}ms` : "-" },
  ];
});

async function refreshJob() {
  const jobId = store.currentJob?.job_id;
  if (!jobId) return;
  loading.value = true;
  try {
    jobDetail.value = await api.job(jobId);
    store.currentJob = jobDetail.value;
    if (jobDetail.value.repo_id) store.repoId = jobDetail.value.repo_id;
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  await store.loadTraces();
  await refreshJob();
});
</script>

<template>
  <section class="view-stack monitor-page">
    <div class="view-head">
      <div>
        <h2>监控</h2>
        <p>查看分析任务进度、LLM 调用痕迹和 token 消耗。</p>
      </div>
      <div>
        <el-button :loading="loading" @click="refreshJob" :disabled="!store.currentJob?.job_id">刷新任务</el-button>
        <el-button @click="store.loadTraces">刷新 Trace</el-button>
      </div>
    </div>

    <div class="monitor-stats">
      <div v-for="item in monitorStats" :key="item.label" class="monitor-stat">
        <strong>{{ item.value }}</strong>
        <span>{{ item.label }}</span>
      </div>
    </div>

    <el-card shadow="never" class="monitor-card">
      <template #header>
        <div class="card-header">
          <span>当前任务</span>
          <el-tag v-if="store.currentJob" :type="store.currentJob.status === 'failed' ? 'danger' : 'success'" effect="plain">
            {{ store.currentJob.status }}
          </el-tag>
        </div>
      </template>
      <el-empty v-if="!store.currentJob" description="还没有从本界面启动的分析任务" :image-size="90" />
      <template v-else>
        <div class="job-summary">
          <div><span>Job ID</span><strong>{{ store.currentJob.job_id }}</strong></div>
          <div><span>仓库</span><strong>{{ store.currentJob.repo_id || "-" }}</strong></div>
          <div><span>当前节点</span><strong>{{ store.currentJob.current_node?.name || store.currentJob.current_node || "-" }}</strong></div>
          <div><span>耗时</span><strong>{{ store.currentJob.elapsed_ms || 0 }}ms</strong></div>
        </div>
        <el-collapse class="mt-12">
          <el-collapse-item title="任务原始数据" name="raw-job">
            <pre class="pre-box">{{ JSON.stringify(store.currentJob, null, 2) }}</pre>
          </el-collapse-item>
        </el-collapse>
      </template>
    </el-card>

    <el-card shadow="never" class="monitor-card">
      <template #header>
        <div class="card-header">
          <span>最近 Trace</span>
          <span class="muted">Token 为 provider usage 优先；旧记录无 usage 时按字符数估算。</span>
        </div>
      </template>
      <el-table :data="traceRows" stripe height="430" class="trace-table">
        <el-table-column prop="created_at" label="时间" min-width="190" show-overflow-tooltip />
        <el-table-column prop="actor" label="发起方" min-width="150" />
        <el-table-column prop="purpose" label="用途" min-width="180" show-overflow-tooltip />
        <el-table-column prop="model" label="模型" min-width="150" />
        <el-table-column label="Token" min-width="150">
          <template #default="{ row }">
            <strong>{{ row.totalTokens.toLocaleString() }}</strong>
            <span class="muted"> {{ row.tokenMode }}</span>
          </template>
        </el-table-column>
        <el-table-column label="输入/输出" min-width="130">
          <template #default="{ row }">{{ row.inputTokens }} / {{ row.outputTokens }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="90" />
        <el-table-column label="耗时" width="110">
          <template #default="{ row }">{{ row.latency_ms ?? "-" }}ms</template>
        </el-table-column>
      </el-table>
    </el-card>
  </section>
</template>

<style scoped>
.monitor-page {
  gap: 12px;
}

.monitor-stats,
.job-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.monitor-stat,
.job-summary > div {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  padding: 12px;
}

.monitor-stat strong {
  display: block;
  font-size: 22px;
  line-height: 1;
}

.monitor-stat span,
.job-summary span {
  display: block;
  color: var(--muted);
  font-size: 12px;
  margin-top: 6px;
}

.job-summary strong {
  display: block;
  overflow-wrap: anywhere;
  margin-top: 4px;
}

.monitor-card :deep(.el-card__body) {
  padding: 14px 18px;
}

.trace-table {
  width: 100%;
}

.trace-table :deep(.el-scrollbar__bar.is-horizontal) {
  height: 10px;
}

.trace-table :deep(.el-scrollbar__bar.is-horizontal .el-scrollbar__thumb) {
  background: #98a2b3;
}

@media (max-width: 980px) {
  .monitor-stats,
  .job-summary {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 620px) {
  .monitor-stats,
  .job-summary {
    grid-template-columns: 1fr;
  }
}
</style>
