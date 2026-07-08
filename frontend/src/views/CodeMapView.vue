<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import CodeMapFileCard from "@/components/CodeMapFileCard.vue";
import StaticFlowMap from "@/components/StaticFlowMap.vue";
import { useAppStore } from "@/stores/app";

const store = useAppStore();
const keyword = ref("");
const moduleName = ref("");
const displayMode = ref("files");

const files = computed(() => store.codeMap?.files || store.codeMap?.top_files || []);
const modules = computed(() => [...new Set(files.value.map((file: any) => file.module).filter(Boolean))]);
const filteredFiles = computed(() =>
  files.value
    .filter((file: any) => !file.path?.startsWith("data/repos/"))
    .filter((file: any) => !moduleName.value || file.module === moduleName.value)
    .filter((file: any) => {
      const text = `${file.path} ${file.value} ${file.role} ${file.classification_reason}`.toLowerCase();
      return !keyword.value || text.includes(keyword.value.toLowerCase());
    }),
);
const metrics = computed(() => {
  const summary = store.codeMap?.summary || {};
  return [
    { label: "文件", value: summary.file_count ?? summary.total_files ?? files.value.length },
    { label: "类", value: summary.class_count ?? summary.total_classes ?? "-" },
    { label: "函数/方法", value: summary.function_count ?? summary.total_functions ?? "-" },
    { label: "过滤后", value: filteredFiles.value.length },
  ];
});
const activeNames = computed(() => filteredFiles.value.slice(0, 6).map((file: any) => file.path));

onMounted(async () => {
  if (store.repoId && !store.codeMap) await store.loadCodeMap();
});
</script>

<template>
  <section class="view-stack code-map-page">
    <div class="map-hero">
      <div>
        <h2>代码价值地图</h2>
        <p>从功能、入口、调用链和文件职责多个维度理解代码价值。</p>
      </div>
      <div class="map-hero-actions">
        <div class="map-stat" v-for="item in metrics" :key="item.label">
          <strong>{{ item.value }}</strong>
          <span>{{ item.label }}</span>
        </div>
        <el-button type="primary" @click="store.loadCodeMap" :disabled="!store.repoId">加载地图</el-button>
      </div>
    </div>

    <el-card shadow="never" class="map-filter-card">
      <div class="toolbar">
        <el-input v-model="keyword" clearable placeholder="按路径、能力或分类依据过滤" />
        <el-select v-model="moduleName" clearable placeholder="模块">
          <el-option v-for="item in modules" :key="item" :label="item" :value="item" />
        </el-select>
      </div>
        <el-segmented
        v-model="displayMode"
        class="map-mode-switch"
        :options="[
          { label: '阅读档案', value: 'files' },
          { label: '功能流图', value: 'flow' },
        ]"
      />
    </el-card>

    <el-empty v-if="!store.codeMap" description="选择仓库并加载 Code Map" />
    <StaticFlowMap v-else-if="displayMode === 'flow'" :files="filteredFiles" />
    <el-collapse v-else :model-value="activeNames" class="map-file-list">
      <CodeMapFileCard v-for="file in filteredFiles" :key="file.path" :file="file" class="map-file-item" />
    </el-collapse>
  </section>
</template>

<style scoped>
.code-map-page {
  gap: 10px;
}

.map-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  padding: 12px 16px;
}

.map-hero h2 {
  margin: 0;
  font-size: 22px;
}

.map-hero p {
  margin: 6px 0 0;
  color: var(--muted);
}

.map-hero-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.map-stat {
  min-width: 82px;
  border-left: 1px solid var(--line);
  padding-left: 12px;
}

.map-stat strong {
  display: block;
  font-size: 22px;
  line-height: 1;
}

.map-stat span {
  color: var(--muted);
  font-size: 12px;
}

.map-filter-card :deep(.el-card__body) {
  padding: 10px 12px;
}

.map-filter-card .toolbar {
  margin-bottom: 0;
}

.map-filter-card :deep(.el-card__body) {
  display: grid;
  gap: 10px;
}

.map-mode-switch {
  justify-self: start;
}

.map-file-list {
  border-top: 0;
}

.map-file-list :deep(.el-collapse-item) {
  margin-bottom: 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  overflow: hidden;
}

.map-file-list :deep(.el-collapse-item__header) {
  border-bottom: 1px solid #edf1f7;
  padding: 12px 14px;
}

.map-file-list :deep(.el-collapse-item__wrap) {
  border-bottom: 0;
}

.map-file-list :deep(.el-collapse-item__content) {
  padding: 0;
}

@media (max-width: 900px) {
  .map-hero {
    align-items: flex-start;
    flex-direction: column;
  }

  .map-hero-actions {
    justify-content: flex-start;
  }
}
</style>
