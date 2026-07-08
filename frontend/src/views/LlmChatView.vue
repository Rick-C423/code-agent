<script setup lang="ts">
import { onMounted } from "vue";

import { useAppStore } from "@/stores/app";

const store = useAppStore();

const traceMeta: Record<string, { actor: string; purpose: string; title: string }> = {
  chat_answer: {
    actor: "问答 Agent",
    purpose: "根据用户问题组织工具结果并生成最终回答",
    title: "仓库问答",
  },
  code_map_classification: {
    actor: "Code Map 服务",
    purpose: "批量判断文件所属模块，并生成中文分类依据",
    title: "代码地图分类",
  },
  project_logic_understanding: {
    actor: "Project Logic 服务",
    purpose: "理解文件运行职责、关键方法和项目执行脉络",
    title: "项目逻辑理解",
  },
  config_validation: {
    actor: "配置中心",
    purpose: "验证 LLM 供应商、模型和密钥配置是否可用",
    title: "LLM 配置验证",
  },
  embedding_validation: {
    actor: "配置中心",
    purpose: "验证 Embedding 供应商、模型和密钥配置是否可用",
    title: "Embedding 配置验证",
  },
  embedding: {
    actor: "Embedding 服务",
    purpose: "为代码片段生成向量，用于 RAG 索引或检索",
    title: "向量生成",
  },
};

function metaOf(trace: any) {
  return traceMeta[trace.type] || {
    actor: trace.provider || "系统",
    purpose: trace.task_type || "模型调用",
    title: trace.type || "LLM 调用",
  };
}

function roleLabel(role: string) {
  if (role === "system") return "系统提示";
  if (role === "user") return "用户输入";
  if (role === "assistant") return "模型回复";
  if (role === "tool") return "工具结果";
  return role || "消息";
}

function preview(value: unknown, max = 520) {
  if (!value) return "";
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return text.length > max ? `${text.slice(0, max)}...` : text;
}

function responseText(trace: any) {
  return trace.response?.content || trace.response?.text || trace.error || "";
}

onMounted(store.loadTraces);
</script>

<template>
  <section class="view-stack trace-page">
    <div class="view-head">
      <div>
        <h2>LLM Trace</h2>
        <p>查看每次模型调用的发起方、用途、请求、响应、错误和耗时。</p>
      </div>
      <el-button @click="store.loadTraces">刷新</el-button>
    </div>

    <el-empty v-if="!store.traces.length" description="暂无 LLM Trace" />
    <el-collapse v-else class="trace-list">
      <el-collapse-item v-for="trace in store.traces" :key="trace.trace_id || trace.id" :name="trace.trace_id || trace.id">
        <template #title>
          <div class="trace-title">
            <div>
              <strong>{{ metaOf(trace).title }}</strong>
              <span>{{ trace.created_at || "" }}</span>
            </div>
            <div class="trace-title-tags">
              <el-tag size="small" effect="plain">{{ metaOf(trace).actor }}</el-tag>
              <el-tag size="small" :type="trace.status === 'ok' ? 'success' : 'danger'" effect="plain">{{ trace.status || "-" }}</el-tag>
              <el-tag size="small" type="info" effect="plain">{{ trace.latency_ms ?? "-" }}ms</el-tag>
            </div>
          </div>
        </template>

        <div class="trace-card-body">
          <div class="trace-summary-grid">
            <div>
              <span>发起方</span>
              <strong>{{ metaOf(trace).actor }}</strong>
            </div>
            <div>
              <span>用途</span>
              <strong>{{ metaOf(trace).purpose }}</strong>
            </div>
            <div>
              <span>模型</span>
              <strong>{{ trace.model || "-" }}</strong>
            </div>
            <div>
              <span>仓库 / 任务</span>
              <strong>{{ trace.repo_id || "未绑定仓库" }}{{ trace.task_type ? ` · ${trace.task_type}` : "" }}</strong>
            </div>
          </div>

          <div v-if="(trace.tools || []).length" class="trace-section">
            <strong>涉及工具</strong>
            <div class="tag-row">
              <el-tag v-for="tool in trace.tools" :key="tool" effect="plain">{{ tool }}</el-tag>
            </div>
          </div>

          <div class="trace-columns">
            <section>
              <h4>请求消息</h4>
              <div v-if="!(trace.messages || []).length" class="muted">没有记录 messages。</div>
              <div v-for="(message, index) in (trace.messages || []).slice(0, 4)" :key="index" class="message-card">
                <div class="message-head">
                  <el-tag size="small" effect="plain">{{ roleLabel(message.role) }}</el-tag>
                </div>
                <pre>{{ preview(message.content) }}</pre>
              </div>
            </section>
            <section>
              <h4>模型响应</h4>
              <pre class="response-box">{{ preview(responseText(trace), 1200) || "没有响应内容。" }}</pre>
            </section>
          </div>

          <el-collapse class="trace-raw">
            <el-collapse-item title="原始 JSON" name="raw">
              <pre class="pre-box">{{ JSON.stringify(trace, null, 2) }}</pre>
            </el-collapse-item>
          </el-collapse>
        </div>
      </el-collapse-item>
    </el-collapse>
  </section>
</template>

<style scoped>
.trace-list :deep(.el-collapse-item) {
  margin-bottom: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  overflow: hidden;
}

.trace-list :deep(.el-collapse-item__header) {
  border-bottom: 1px solid #edf1f7;
  padding: 12px 14px;
}

.trace-list :deep(.el-collapse-item__wrap) {
  border-bottom: 0;
}

.trace-list :deep(.el-collapse-item__content) {
  padding: 0;
}

.trace-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-width: 0;
}

.trace-title > div:first-child {
  display: grid;
  gap: 3px;
  min-width: 0;
}

.trace-title strong {
  font-size: 15px;
}

.trace-title span {
  color: var(--muted);
  font-weight: 400;
}

.trace-title-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.trace-card-body {
  padding: 14px;
}

.trace-summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.trace-summary-grid > div {
  border: 1px solid #e6ebf3;
  border-radius: 8px;
  background: #f8fafc;
  padding: 10px 12px;
}

.trace-summary-grid span {
  display: block;
  color: var(--muted);
  font-size: 12px;
  margin-bottom: 4px;
}

.trace-summary-grid strong {
  overflow-wrap: anywhere;
}

.trace-section {
  margin-top: 14px;
}

.trace-section .tag-row {
  margin-top: 8px;
}

.trace-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
  margin-top: 14px;
}

.trace-columns h4 {
  margin: 0 0 8px;
}

.message-card,
.response-box {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfcfe;
  padding: 10px;
}

.message-card + .message-card {
  margin-top: 8px;
}

.message-head {
  margin-bottom: 6px;
}

.message-card pre,
.response-box {
  max-height: 280px;
  overflow: auto;
  white-space: pre-wrap;
  word-break: break-word;
  margin: 0;
}

.trace-raw {
  margin-top: 12px;
}

@media (max-width: 1000px) {
  .trace-summary-grid,
  .trace-columns {
    grid-template-columns: 1fr;
  }

  .trace-title {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
