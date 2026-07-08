<script setup lang="ts">
defineProps<{ items: Array<{ label: string; value: string | number }> }>();
</script>

<template>
  <div class="metric-grid">
    <div v-for="item in items" :key="item.label" class="metric">
      <strong>{{ item.value }}</strong>
      <span>{{ item.label }}</span>
    </div>
  </div>
</template>
