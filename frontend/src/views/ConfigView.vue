<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";

const form = reactive<Record<string, any>>({});
const validation = ref<any>(null);
const loading = ref(false);

async function load() {
  Object.assign(form, await api.config());
}

async function save() {
  loading.value = true;
  try {
    const payload = { ...form };
    delete payload.llm_api_key_set;
    delete payload.llm_api_key_preview;
    delete payload.embedding_api_key_set;
    delete payload.embedding_api_key_preview;
    await api.saveConfig(payload);
    ElMessage.success("配置已保存");
    await load();
  } finally {
    loading.value = false;
  }
}

async function validate() {
  loading.value = true;
  try {
    validation.value = await api.validateConfig({ ...form, validate_llm: true, validate_embedding: true });
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="view-stack">
    <div class="view-head">
      <div>
        <h2>配置</h2>
        <p>编辑 LLM、Embedding 和本地目录配置。</p>
      </div>
      <div>
        <el-button :loading="loading" @click="validate">验证</el-button>
        <el-button type="primary" :loading="loading" @click="save">保存</el-button>
      </div>
    </div>

    <el-card shadow="never">
      <el-form label-position="top">
        <el-row :gutter="14">
          <el-col :xs="24" :md="12">
            <el-form-item label="LLM Base URL"><el-input v-model="form.llm_base_url" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="LLM Model"><el-input v-model="form.llm_model" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="Embedding Base URL"><el-input v-model="form.embedding_base_url" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="Embedding Model"><el-input v-model="form.embedding_model" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="Repo Base Dir"><el-input v-model="form.repo_base_dir" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="Artifact Base Dir"><el-input v-model="form.artifact_base_dir" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="Vector Base Dir"><el-input v-model="form.vector_base_dir" /></el-form-item>
          </el-col>
          <el-col :xs="24" :md="12">
            <el-form-item label="Max File Size Bytes"><el-input-number v-model="form.max_file_size_bytes" :min="1" /></el-form-item>
          </el-col>
        </el-row>
      </el-form>
    </el-card>

    <el-card v-if="validation" shadow="never">
      <template #header>验证结果</template>
      <pre class="pre-box">{{ JSON.stringify(validation, null, 2) }}</pre>
    </el-card>
  </section>
</template>
