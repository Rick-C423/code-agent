<script setup lang="ts">
import { ref } from "vue";

import { api } from "@/api/client";
import { useAppStore } from "@/stores/app";

const store = useAppStore();
const report = ref<any>(null);
const loading = ref(false);

async function generate() {
  if (!store.repoId) return;
  loading.value = true;
  try {
    report.value = await api.report({ repo_id: store.repoId });
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <section class="view-stack">
    <div class="view-head">
      <div>
        <h2>报告</h2>
        <p>生成当前仓库的 Markdown 分析报告。</p>
      </div>
      <el-button type="primary" :loading="loading" :disabled="!store.repoId" @click="generate">生成报告</el-button>
    </div>

    <el-empty v-if="!report" description="点击生成报告后查看内容" />
    <el-card v-else shadow="never">
      <template #header>{{ report.report_path }}</template>
      <pre class="pre-box report-box">{{ report.content }}</pre>
    </el-card>
  </section>
</template>
