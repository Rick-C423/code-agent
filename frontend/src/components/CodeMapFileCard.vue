<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ file: any; open?: boolean }>();

const methodCount = computed(() =>
  (props.file.classes || []).reduce((total: number, item: any) => total + (item.methods || []).length, 0),
);
const symbolCount = computed(() => (props.file.classes || []).length + methodCount.value + (props.file.functions || []).length);
const entries = computed(() => {
  const methods = (props.file.classes || []).flatMap((item: any) => item.methods || []);
  return [...(props.file.functions || []), ...methods]
    .map((item: any) => item.name)
    .filter((name: string) => name && !name.startsWith("__"))
    .slice(0, 4);
});
const dependencies = computed(() =>
  (props.file.imports || [])
    .filter((item: string) => item.startsWith("app.services."))
    .map((item: string) =>
      item
        .split(".")
        .pop()
        ?.split("_")
        .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
        .join(""),
    )
    .filter(Boolean)
    .slice(0, 4),
);

function kindLabel(kind: string) {
  if (kind === "class") return "类";
  if (kind === "method") return "方法";
  return "函数";
}

function signatureOf(item: any) {
  const args = (item.args || []).join(", ");
  return `${item.name}(${args})`;
}

function decoratorsOf(item: any) {
  return (item.decorators || []).map((name: string) => `@${name}`).join("、");
}
</script>

<template>
  <el-collapse-item :name="file.path">
    <template #title>
      <div class="file-title">
        <div class="file-title-main">
          <strong>{{ file.path }}</strong>
          <el-tag size="small" effect="plain">{{ file.module }}</el-tag>
          <el-tag size="small" type="info" effect="plain">{{ file.line_count }} 行</el-tag>
        </div>
        <span>{{ file.value || file.role }}</span>
      </div>
    </template>

    <div class="file-card-body">
      <div class="summary-strip">
        <div>
          <span>关键入口</span>
          <strong>{{ entries.join("、") || "没有明显入口" }}</strong>
        </div>
        <div>
          <span>依赖服务</span>
          <strong>{{ dependencies.join("、") || "没有明显服务依赖" }}</strong>
        </div>
        <div>
          <span>符号规模</span>
          <strong>{{ symbolCount }} 个符号</strong>
        </div>
      </div>

      <div class="card-section reason-section">
        <strong>分类依据</strong>
        <p>{{ file.classification_reason || "无分类说明" }}</p>
      </div>

      <div class="card-section imports-section">
        <strong>导入</strong>
        <div class="tag-row compact-tags">
          <el-tag v-for="item in (file.imports || []).slice(0, 8)" :key="item" effect="plain">{{ item }}</el-tag>
          <el-tag v-if="(file.imports || []).length > 8" type="info" effect="plain">+{{ file.imports.length - 8 }}</el-tag>
          <span v-if="!(file.imports || []).length" class="muted">没有记录导入。</span>
        </div>
      </div>

      <section class="method-section">
        <div class="method-section-head">
          <div>
            <h4>函数与方法</h4>
            <p>优先看这里：这个文件真正暴露了哪些可调用能力。</p>
          </div>
          <span>{{ (file.functions || []).length }} 个顶层函数 · {{ methodCount }} 个类方法</span>
        </div>

        <el-empty
          v-if="!(file.functions || []).length && !(file.classes || []).length"
          description="没有发现函数或类方法"
          :image-size="72"
        />

        <div v-if="(file.functions || []).length" class="method-group">
          <div class="method-group-title">
            <strong>顶层函数</strong>
            <span>模块直接暴露的入口、路由或工具函数</span>
          </div>
          <div class="method-grid">
            <div v-for="fn in (file.functions || []).slice(0, 16)" :key="fn.name" class="method-card">
              <div class="method-card-main">
                <el-tag size="small" effect="plain">{{ kindLabel("function") }}</el-tag>
                <code>{{ signatureOf(fn) }}</code>
                <span>第 {{ fn.line }} 行</span>
              </div>
              <p>{{ fn.role || fn.docstring || "暂无职责说明。" }}</p>
              <div class="method-meta">
                <span v-if="fn.async">异步函数</span>
                <span v-if="decoratorsOf(fn)">装饰器：{{ decoratorsOf(fn) }}</span>
                <span v-if="fn.returns">返回：{{ fn.returns }}</span>
              </div>
            </div>
          </div>
        </div>

        <div v-if="(file.classes || []).length" class="method-group">
          <div class="method-group-title">
            <strong>类与成员方法</strong>
            <span>先看类职责，再看类内部可调用能力</span>
          </div>
          <div v-for="cls in file.classes || []" :key="cls.name" class="class-block">
            <div class="class-head">
              <div>
                <strong>{{ cls.name }}</strong>
                <p>{{ cls.role || cls.docstring || "暂无类职责说明。" }}</p>
              </div>
              <el-tag effect="plain">第 {{ cls.line }} 行</el-tag>
            </div>
            <div v-if="!(cls.methods || []).length" class="muted">这个类没有发现成员方法。</div>
            <div class="method-grid">
              <div v-for="method in (cls.methods || []).slice(0, 12)" :key="method.name" class="method-card nested">
                <div class="method-card-main">
                  <el-tag size="small" type="success" effect="plain">{{ kindLabel("method") }}</el-tag>
                  <code>{{ signatureOf(method) }}</code>
                  <span>第 {{ method.line }} 行</span>
                </div>
                <p>{{ method.role || method.docstring || "暂无职责说明。" }}</p>
                <div class="method-meta">
                  <span v-if="method.async">异步方法</span>
                  <span v-if="decoratorsOf(method)">装饰器：{{ decoratorsOf(method) }}</span>
                  <span v-if="method.returns">返回：{{ method.returns }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  </el-collapse-item>
</template>

<style scoped>
.file-title {
  display: grid;
  gap: 4px;
  text-align: left;
}

.file-title-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.file-title-main strong {
  font-size: 15px;
}

.file-title span {
  color: var(--muted);
  font-weight: 400;
}

.file-card-body {
  padding: 14px;
}

.summary-strip {
  display: grid;
  grid-template-columns: 1.3fr 1fr 0.55fr;
  gap: 10px;
}

.summary-strip > div {
  border: 1px solid #e6ebf3;
  border-radius: 8px;
  background: #f8fafc;
  padding: 10px 12px;
}

.summary-strip span {
  display: block;
  color: var(--muted);
  font-size: 12px;
  margin-bottom: 4px;
}

.summary-strip strong {
  font-size: 14px;
  font-weight: 650;
  overflow-wrap: anywhere;
}

.card-section {
  margin-top: 14px;
}

.card-section p {
  margin: 6px 0 0;
  color: var(--muted);
}

.reason-section {
  border-left: 3px solid #2f80ed;
  padding-left: 10px;
}

.imports-section {
  display: grid;
  grid-template-columns: 52px minmax(0, 1fr);
  gap: 10px;
  align-items: start;
}

.compact-tags :deep(.el-tag) {
  --el-tag-border-radius: 5px;
}

.method-section {
  border-top: 1px solid #edf1f7;
  margin-top: 16px;
  padding-top: 14px;
}

.method-section-head,
.method-group-title,
.class-head,
.method-card-main,
.method-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.method-section-head,
.method-group-title,
.class-head {
  justify-content: space-between;
}

.method-section-head h4,
.method-section-head p {
  margin: 0;
}

.method-section-head p {
  color: var(--muted);
  margin-top: 3px;
}

.method-section-head span,
.method-group-title span,
.method-card-main span,
.method-meta,
.class-head p {
  color: var(--muted);
}

.method-group {
  margin-top: 12px;
}

.method-group-title {
  border-bottom: 1px solid var(--line);
  padding-bottom: 8px;
  margin-bottom: 8px;
}

.method-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.method-card,
.class-block {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #fbfcfe;
  padding: 10px 12px;
  margin-top: 8px;
}

.method-card.nested {
  margin-top: 0;
  background: #ffffff;
}

.method-card-main {
  flex-wrap: wrap;
}

.method-card-main code {
  color: var(--text);
  font-size: 14px;
  font-weight: 650;
  overflow-wrap: anywhere;
}

.method-card p,
.class-head p {
  margin: 6px 0 0;
}

.method-card p {
  color: #344054;
}

.method-meta {
  flex-wrap: wrap;
  font-size: 12px;
  margin-top: 8px;
}

.method-meta span {
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  padding: 2px 8px;
}

@media (max-width: 860px) {
  .summary-strip,
  .method-grid,
  .imports-section {
    grid-template-columns: 1fr;
  }

  .method-section-head,
  .method-group-title,
  .class-head {
    align-items: flex-start;
    flex-direction: column;
  }

  .method-card.nested {
    margin-left: 0;
  }
}
</style>
