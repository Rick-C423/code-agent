<script setup lang="ts">
import { computed, onMounted } from "vue";

import MetricGrid from "@/components/MetricGrid.vue";
import { useAppStore } from "@/stores/app";

const store = useAppStore();

const metrics = computed(() => {
  const manifest = store.overview?.manifest || {};
  const artifacts = manifest.artifacts || {};
  return [
    { label: "服务状态", value: store.health?.status || "未知" },
    { label: "已登记仓库", value: store.repos.length },
    { label: "当前仓库", value: store.repoId || "未选择" },
    { label: "产物数量", value: Object.keys(artifacts).length },
  ];
});

onMounted(async () => {
  if (!store.health) await store.loadHealth();
  if (!store.repos.length) await store.loadRepos();
  if (store.repoId && !store.overview) await store.loadOverview();
});
</script>

<template>
  <section class="view-stack">
    <div class="view-head">
      <div>
        <h2>总览</h2>
        <p>仓库分析入口、健康状态和持久化分析产物。</p>
      </div>
      <el-button @click="store.loadOverview" :disabled="!store.repoId">刷新产物</el-button>
    </div>

    <MetricGrid :items="metrics" />

    <el-card shadow="never">
      <template #header>当前仓库</template>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="Repo ID">{{ store.repoId || "未选择" }}</el-descriptions-item>
        <el-descriptions-item label="名称">{{ store.selectedRepo?.name || "-" }}</el-descriptions-item>
        <el-descriptions-item label="来源">{{ store.selectedRepo?.source || "-" }}</el-descriptions-item>
        <el-descriptions-item label="路径">{{ store.selectedRepo?.path || "-" }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card shadow="never">
      <template #header>分析产物</template>
      <el-empty v-if="!store.overview" description="选择仓库后加载分析产物" />
      <pre v-else class="pre-box">{{ JSON.stringify(store.overview.manifest || store.overview, null, 2) }}</pre>
    </el-card>
  </section>
</template>
