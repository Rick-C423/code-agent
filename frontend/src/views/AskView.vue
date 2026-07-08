<script setup lang="ts">
import { ref } from "vue";

import { api } from "@/api/client";
import { useAppStore } from "@/stores/app";

const store = useAppStore();
const question = ref("这个项目怎么启动？");
const answer = ref<any>(null);
const loading = ref(false);

async function submit() {
  if (!store.repoId || !question.value.trim()) return;
  loading.value = true;
  try {
    answer.value = await api.chat({ repo_id: store.repoId, question: question.value });
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <section class="view-stack">
    <div class="view-head">
      <div>
        <h2>问答</h2>
        <p>基于当前仓库的结构、代码地图和 RAG 证据回答问题。</p>
      </div>
    </div>

    <el-card shadow="never">
      <el-input v-model="question" type="textarea" :rows="4" placeholder="输入关于当前仓库的问题" />
      <div class="toolbar align-right">
        <el-button type="primary" :loading="loading" :disabled="!store.repoId" @click="submit">发送</el-button>
      </div>
    </el-card>

    <el-card v-if="answer" shadow="never">
      <template #header>回答</template>
      <p class="answer-text">{{ answer.answer }}</p>
      <el-collapse>
        <el-collapse-item title="引用与调试信息" name="debug">
          <pre class="pre-box">{{ JSON.stringify(answer, null, 2) }}</pre>
        </el-collapse-item>
      </el-collapse>
    </el-card>
  </section>
</template>
