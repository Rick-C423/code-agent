import { createRouter, createWebHashHistory } from "vue-router";

const routes = [
  { path: "/", redirect: "/overview" },
  { path: "/overview", component: () => import("@/views/OverviewView.vue") },
  { path: "/structure", component: () => import("@/views/StructureView.vue") },
  { path: "/code-map", component: () => import("@/views/CodeMapView.vue") },
  { path: "/project-logic", component: () => import("@/views/ProjectLogicView.vue") },
  { path: "/ask", component: () => import("@/views/AskView.vue") },
  { path: "/report", component: () => import("@/views/ReportView.vue") },
  { path: "/config", component: () => import("@/views/ConfigView.vue") },
  { path: "/monitor", component: () => import("@/views/MonitorView.vue") },
  { path: "/llm-chat", component: () => import("@/views/LlmChatView.vue") },
];

export default createRouter({
  history: createWebHashHistory(),
  routes,
});
