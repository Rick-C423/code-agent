<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";

import { useAppStore } from "@/stores/app";

const store = useAppStore();
const router = useRouter();
const route = useRoute();
const activeTab = ref(route.path);

const tabs = [
  { path: "/overview", label: "总览" },
  { path: "/structure", label: "结构" },
  { path: "/code-map", label: "代码地图" },
  { path: "/project-logic", label: "项目逻辑" },
  { path: "/ask", label: "问答" },
  { path: "/report", label: "报告" },
  { path: "/config", label: "配置" },
  { path: "/monitor", label: "监控" },
  { path: "/llm-chat", label: "LLM 对话" },
];

const activeRepoText = () => store.repoId || "未选择仓库";
const isCodeMap = () => activeTab.value === "/code-map";

const analyzing = ref(false);

watch(
  () => route.path,
  (path) => {
    activeTab.value = path;
  },
);

function changeTab(path: string | number) {
  router.push(String(path));
}

async function runAnalyze() {
  if (!store.repoInput.trim()) {
    ElMessage.warning("请输入本地路径或 GitHub 地址");
    return;
  }
  analyzing.value = true;
  try {
    await store.analyze();
    await store.loadRepos();
    ElMessage.success("分析任务已创建，可在监控页查看进度");
    await router.push("/monitor");
  } catch (error) {
    store.setError(error);
    ElMessage.error(store.error);
  } finally {
    analyzing.value = false;
  }
}

async function refreshRepos() {
  try {
    await store.loadRepos();
  } catch (error) {
    store.setError(error);
    ElMessage.error(store.error);
  }
}

onMounted(async () => {
  await Promise.allSettled([store.loadHealth(), store.loadRepos()]);
});
</script>

<template>
  <el-config-provider namespace="el">
    <div class="app-shell" :class="{ 'code-map-shell': isCodeMap() }">
      <header class="topbar">
        <div>
          <h1>AI Repository Copilot</h1>
          <p>输入 GitHub 地址或本地路径，分析仓库结构、技术栈、文件职责、关键方法和项目报告。</p>
        </div>
        <div class="topbar-actions">
          <el-tag type="success" effect="light">{{ store.health?.status || "checking" }}</el-tag>
          <el-tag>{{ store.health?.mode === "ai_enhanced" ? "AI 增强" : "基础分析" }}</el-tag>
        </div>
      </header>

      <el-container class="workspace" :class="{ 'code-map-workspace': isCodeMap() }">
        <el-aside :width="isCodeMap() ? '250px' : '300px'" class="sidebar">
          <el-card shadow="never">
            <template #header>仓库</template>
            <el-segmented v-model="store.sourceMode" :options="[
              { label: '本地路径', value: 'local' },
              { label: 'GitHub URL', value: 'github' },
            ]" />
            <el-input v-model="store.repoInput" class="mt-12" clearable />
            <el-button class="mt-12" type="primary" :loading="analyzing" @click="runAnalyze">分析</el-button>
            <p class="hint">本地演示可使用当前项目路径。</p>
          </el-card>

          <el-card shadow="never">
            <template #header>
              <div class="card-header">
                <span>已分析仓库</span>
                <el-button link type="primary" @click="refreshRepos">刷新</el-button>
              </div>
            </template>
            <el-select v-model="store.repoId" filterable clearable placeholder="选择仓库" @change="store.selectRepo">
              <el-option v-for="repo in store.repos" :key="repo.repo_id" :label="`${repo.name} | ${repo.repo_id}`" :value="repo.repo_id" />
            </el-select>
          </el-card>

          <el-card shadow="never">
            <template #header>模式</template>
            <p class="hint">文件、类、方法说明来自 AST、命名规则、目录分层、装饰器识别和可选 LLM 复核。</p>
          </el-card>
        </el-aside>

        <el-main class="main-panel">
          <nav class="workspace-nav">
            <div class="nav-tabs">
              <button
                v-for="tab in tabs"
                :key="tab.path"
                type="button"
                :class="{ active: activeTab === tab.path }"
                @click="changeTab(tab.path)"
              >
                {{ tab.label }}
              </button>
            </div>
            <div class="repo-pill" :title="activeRepoText()">
              <span>当前仓库</span>
              <strong>{{ activeRepoText() }}</strong>
            </div>
          </nav>
          <router-view />
        </el-main>
      </el-container>
    </div>
  </el-config-provider>
</template>
