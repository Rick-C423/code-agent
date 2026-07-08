<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import MetricGrid from "@/components/MetricGrid.vue";
import ProjectLogicFileCard from "@/components/ProjectLogicFileCard.vue";
import { useAppStore } from "@/stores/app";

const store = useAppStore();
const keyword = ref("");

const notes = computed(() => store.projectLogic?.file_notes || []);
const filteredNotes = computed(() =>
  notes.value
    .filter((note: any) => !note.path?.startsWith("data/repos/"))
    .filter((note: any) => {
      const text = `${note.path} ${note.rule_summary} ${note.llm_summary} ${note.runtime_role}`.toLowerCase();
      return !keyword.value || text.includes(keyword.value.toLowerCase());
    }),
);
const metrics = computed(() => [
  { label: "运行步骤", value: (store.projectLogic?.runtime_flow || []).length },
  { label: "文件职责", value: notes.value.length },
  { label: "调用关系", value: (store.projectLogic?.edges || []).length },
  { label: "过滤后", value: filteredNotes.value.length },
]);
const activeNames = computed(() => filteredNotes.value.slice(0, 4).map((note: any) => note.path));

onMounted(async () => {
  if (store.repoId && !store.projectLogic) await store.loadProjectLogic();
});
</script>

<template>
  <section class="view-stack">
    <div class="view-head">
      <div>
        <h2>项目逻辑</h2>
        <p>围绕运行脉络、关键方法和文件职责解释项目如何工作。</p>
      </div>
      <el-button type="primary" @click="store.loadProjectLogic" :disabled="!store.repoId">加载逻辑</el-button>
    </div>

    <MetricGrid :items="metrics" />

    <el-empty v-if="!store.projectLogic" description="选择仓库并加载 Project Logic" />
    <template v-else>
      <el-card shadow="never">
        <template #header>运行脉络</template>
        <el-timeline>
          <el-timeline-item v-for="item in store.projectLogic.runtime_flow || []" :key="item.step" :timestamp="item.step">
            <strong>{{ item.title }}</strong>
            <p>{{ item.description }}</p>
          </el-timeline-item>
        </el-timeline>
      </el-card>

      <el-card shadow="never">
        <template #header>文件阅读档案</template>
        <div class="toolbar">
          <el-input v-model="keyword" clearable placeholder="按路径、职责或能力过滤" />
        </div>
        <el-collapse :model-value="activeNames">
          <ProjectLogicFileCard v-for="note in filteredNotes" :key="note.path" :note="note" />
        </el-collapse>
      </el-card>
    </template>
  </section>
</template>
