<script setup lang="ts">
defineProps<{ note: any }>();

function kindLabel(kind: string) {
  if (kind === "class") return "类";
  if (kind === "method") return "方法";
  return "函数";
}

function shortName(name: string) {
  return name?.split(".").pop() || name;
}
</script>

<template>
  <el-collapse-item :name="note.path">
    <template #title>
      <div class="logic-title">
        <strong>{{ note.path }}</strong>
        <span>{{ note.module }} · {{ note.source || "rule" }} · 置信度 {{ note.confidence ?? "-" }}</span>
      </div>
    </template>
    <p>{{ note.llm_summary || note.rule_summary }}</p>
    <p><strong>运行职责</strong><br />{{ note.runtime_role }}</p>

    <section class="logic-method-section">
      <div class="logic-method-head">
        <h4>关键方法</h4>
        <span>{{ (note.symbol_details || []).length }} 个符号</span>
      </div>
      <div v-if="!(note.symbol_details || []).length" class="muted">没有方法明细。</div>
      <div v-for="item in (note.symbol_details || []).slice(0, 14)" :key="`${item.kind}-${item.name}-${item.line}`" class="logic-method-card">
        <div class="logic-method-main">
          <el-tag size="small" effect="plain">{{ kindLabel(item.kind) }}</el-tag>
          <strong>{{ shortName(item.name) }}</strong>
          <small v-if="item.line">第 {{ item.line }} 行</small>
        </div>
        <p>{{ item.role }}</p>
      </div>
    </section>

    <el-collapse v-if="(note.key_evidence || []).length" class="evidence-collapse">
      <el-collapse-item title="证据" name="evidence">
        <pre class="pre-box">{{ JSON.stringify((note.key_evidence || []).slice(0, 8), null, 2) }}</pre>
      </el-collapse-item>
    </el-collapse>
  </el-collapse-item>
</template>

<style scoped>
.logic-title {
  display: grid;
  gap: 4px;
  text-align: left;
}

.logic-title span {
  color: var(--muted);
  font-weight: 400;
}

.logic-method-section {
  margin-top: 12px;
}

.logic-method-head,
.logic-method-main {
  display: flex;
  align-items: center;
  gap: 8px;
}

.logic-method-head {
  justify-content: space-between;
}

.logic-method-head h4 {
  margin: 0;
}

.logic-method-head span,
.logic-method-main small,
.logic-method-card p {
  color: var(--muted);
}

.logic-method-card {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfcfe;
  padding: 10px 12px;
  margin-top: 8px;
}

.logic-method-main {
  flex-wrap: wrap;
}

.logic-method-card p {
  margin: 4px 0 0;
}

.evidence-collapse {
  margin-top: 12px;
}
</style>
