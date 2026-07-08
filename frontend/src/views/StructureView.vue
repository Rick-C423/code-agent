<script setup lang="ts">
import { computed, onMounted } from "vue";

import MetricGrid from "@/components/MetricGrid.vue";
import { useAppStore } from "@/stores/app";

const store = useAppStore();

const metrics = computed(() => {
  const data = store.structure || {};
  return [
    { label: "核心目录", value: (data.core_directories || []).length },
    { label: "模块", value: (data.modules || []).length },
    { label: "调用关系", value: (data.edges || []).length },
    { label: "架构特征", value: (data.architecture_patterns || []).length },
  ];
});

onMounted(async () => {
  if (store.repoId && !store.structure) await store.loadStructure();
});
</script>

<template>
  <section class="view-stack">
    <div class="view-head">
      <div>
        <h2>项目结构</h2>
        <p>按目录、模块和依赖关系理解项目边界。</p>
      </div>
      <el-button type="primary" @click="store.loadStructure" :disabled="!store.repoId">加载结构</el-button>
    </div>

    <MetricGrid :items="metrics" />

    <el-empty v-if="!store.structure" description="选择仓库并加载结构数据" />
    <template v-else>
      <el-card shadow="never">
        <template #header>模块</template>
        <el-row :gutter="12">
          <el-col v-for="module in store.structure.modules || []" :key="module.name" :xs="24" :md="12">
            <el-card shadow="never" class="inner-card">
              <strong>{{ module.name }}</strong>
              <p>{{ module.description }}</p>
              <div class="tag-row">
                <el-tag effect="plain">{{ module.file_count }} 文件</el-tag>
                <el-tag effect="plain">{{ module.class_count }} 类</el-tag>
                <el-tag effect="plain">{{ module.function_count }} 函数</el-tag>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </el-card>

      <el-card shadow="never">
        <template #header>目录树</template>
        <pre class="pre-box">{{ JSON.stringify(store.structure.tree, null, 2) }}</pre>
      </el-card>
    </template>
  </section>
</template>
