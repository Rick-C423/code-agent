<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Background } from "@vue-flow/background";
import { Controls } from "@vue-flow/controls";
import { MarkerType, Position, VueFlow } from "@vue-flow/core";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/core/dist/theme-default.css";
import "@vue-flow/controls/dist/style.css";

type Capability = {
  id: string;
  file: any;
  owner: string;
  kind: string;
  item: any;
};

const props = defineProps<{ files: any[] }>();

const selectedCapabilityId = ref("");
const search = ref("");
const featureFilter = ref("");
const leftCollapsed = ref(false);
const rightCollapsed = ref(true);
const graphMode = ref("business");

const cleanFiles = computed(() =>
  (props.files || [])
    .filter((file) => file.path && !file.path.startsWith("data/repos/"))
    .filter((file) => !file.path.startsWith("app/static/legacy/")),
);

const capabilities = computed<Capability[]>(() =>
  cleanFiles.value.flatMap((file) => {
    const topLevel = (file.functions || []).map((fn: any) => toCapability(file, "", "函数", fn));
    const methods = (file.classes || []).flatMap((cls: any) =>
      (cls.methods || []).map((method: any) => toCapability(file, cls.name, "方法", method)),
    );
    return [...topLevel, ...methods].filter((capability) => capability.item.name && !capability.item.name.startsWith("__"));
  }),
);

const featureOptions = computed(() => [...new Set(capabilities.value.map((capability) => featureGroup(capability)).filter(Boolean))]);

const filteredCapabilities = computed(() => {
  const key = search.value.trim().toLowerCase();
  return capabilities.value
    .filter((capability) => !featureFilter.value || featureGroup(capability) === featureFilter.value)
    .filter((capability) => {
      const text = [
        featureGroup(capability),
        featureLabel(capability),
        capability.file.path,
        capability.file.module,
        signature(capability),
        capability.item.role,
        triggerOf(capability),
        inputOf(capability).join(" "),
        processOf(capability).join(" "),
        outputOf(capability).join(" "),
      ]
        .join(" ")
        .toLowerCase();
      return !key || text.includes(key);
    })
    .sort((a, b) => importanceScore(b) - importanceScore(a))
    .slice(0, 120);
});

const selectedCapability = computed(
  () => filteredCapabilities.value.find((capability) => capability.id === selectedCapabilityId.value) || filteredCapabilities.value[0],
);

const graph = computed(() => buildGraph(selectedCapability.value, graphMode.value));

const graphNodes = computed(() => graph.value.nodes);
const graphEdges = computed(() => graph.value.edges);
const workbenchStyle = computed(() => ({
  gridTemplateColumns: `${leftCollapsed.value ? "0" : "270px"} minmax(760px, 1fr) ${rightCollapsed.value ? "0" : "300px"}`,
}));
const relatedCapabilities = computed(() => {
  const selected = selectedCapability.value;
  if (!selected) return [];
  const calls = callNames(selected);
  return filteredCapabilities.value
    .filter((capability) => capability.id !== selected.id)
    .filter((capability) => calls.some((call: string) => call.includes(capability.item.name) || call.includes(capability.owner)))
    .slice(0, 8);
});

function toCapability(file: any, owner: string, kind: string, item: any): Capability {
  return {
    id: `${file.path}::${owner}::${item.name}::${item.line || 0}`,
    file,
    owner,
    kind,
    item,
  };
}

function contractOf(capability: Capability | undefined) {
  return capability?.item?.io_contract || {};
}

function signature(capability: Capability) {
  const args = (capability.item.args || []).join(", ");
  const owner = capability.owner ? `${capability.owner}.` : "";
  return `${owner}${capability.item.name}(${args})`;
}

function decorators(capability: Capability) {
  return capability.item.decorators || [];
}

function triggerOf(capability: Capability | undefined) {
  if (!capability) return "未选择功能";
  const contract = contractOf(capability);
  if (contract.trigger?.label) return contract.trigger.label;
  const decos = decorators(capability).join(" ");
  if (/router\.(get|post|put|delete|patch)|app\.(get|post|put|delete|patch)/.test(decos)) return "HTTP 路由调用";
  if (/middleware/.test(decos)) return "请求中间件触发";
  if (/exception_handler/.test(decos)) return "异常处理器触发";
  if (/asynccontextmanager/.test(decos)) return "应用生命周期触发";
  if (capability.file.module === "Tool") return "Agent / MCP 工具调用";
  if (capability.file.module === "Service") return "API、Agent 或工具层调用";
  return "模块内部或外部代码调用";
}

function inputOf(capability: Capability | undefined) {
  if (!capability) return [];
  const contract = contractOf(capability);
  if ((contract.inputs || []).length) {
    return contract.inputs.map((item: any) => {
      const type = item.type ? `: ${item.type}` : "";
      const source = item.source ? `（${sourceLabel(item.source)}）` : "";
      return `${item.name}${type}${source}`;
    });
  }
  const args = (capability.item.args || []).filter((arg: string) => !["self", "_"].includes(arg));
  return args.length ? args : ["无显式输入参数"];
}

function processOf(capability: Capability | undefined) {
  if (!capability) return [];
  const contract = contractOf(capability);
  if ((contract.process_steps || []).length || (contract.calls || []).length) {
    const calls = callNames(capability);
    const dependencies = dependencyCallNames(capability);
    return [
      ...(contract.process_steps || []),
      ...(dependencies.length ? [`依赖服务：${dependencies.join("、")}`] : []),
      ...calls.slice(0, 8).map((call: string) => `调用：${callStepTitle(call)}（${call}）`),
    ];
  }
  const steps = [];
  if (capability.item.role) steps.push(capability.item.role);
  const services = dependencyServices(capability).slice(0, 6);
  if (services.length) steps.push(`依赖服务：${services.join("、")}`);
  return steps.length ? steps : ["执行函数体中的本地处理逻辑。"];
}

function outputOf(capability: Capability | undefined) {
  if (!capability) return [];
  const contract = contractOf(capability);
  if ((contract.outputs || []).length) {
    return contract.outputs.map((item: any) => {
      const fields = (item.fields || []).length ? `：${item.fields.slice(0, 8).join("、")}` : "";
      return `${item.type || "unknown"}${fields}`;
    });
  }
  if (capability.item.returns) return [`返回：${capability.item.returns}`];
  if (/router\./.test(decorators(capability).join(" "))) return ["HTTP 响应模型或 JSON 数据"];
  return ["未声明返回类型"];
}

function outputTitle(output: string) {
  if (/^dict\b/.test(output)) return "响应数据";
  if (/^payload\b/.test(output)) return "结构化结果";
  if (/^unknown\b/.test(output)) return "未确认结构";
  if (/Response/.test(output)) return output.replace(/Response.*/, "响应模型");
  return output;
}

function sideEffectsOf(capability: Capability | undefined) {
  if (!capability) return [];
  return contractOf(capability).side_effects || [];
}

function rawCallNames(capability: Capability | undefined) {
  if (!capability) return [];
  return contractOf(capability).calls || [];
}

function callNames(capability: Capability | undefined) {
  return rawCallNames(capability).filter((call: string) => isSignificantCall(call));
}

function dependencyCallNames(capability: Capability | undefined) {
  const fromCalls = rawCallNames(capability)
    .filter((call: string) => isConstructorCall(call))
    .filter((call: string) => !isFrameworkCall(call))
    .filter((call: string) => !isSchemaCall(call));
  const fromImports = capability ? dependencyServices(capability).map((item: string) => toPascalName(item)) : [];
  return [...new Set([...fromCalls, ...fromImports])].slice(0, 6);
}

function isSignificantCall(call: string) {
  if (!call || isFrameworkCall(call) || isSchemaCall(call) || isConstructorCall(call)) return false;
  return call.includes(".") || call.includes("_");
}

function isFrameworkCall(call: string) {
  return /^(router|app)\./.test(call) || ["Depends", "APIRouter"].includes(call);
}

function isSchemaCall(call: string) {
  return /(Request|Response|Summary|Item|Model|DTO|Payload)$/.test(call);
}

function isConstructorCall(call: string) {
  return /^[A-Z][A-Za-z0-9_]*$/.test(call);
}

function toPascalName(value: string) {
  return value
    .split(/[_-]/)
    .filter(Boolean)
    .map((part) => `${part.charAt(0).toUpperCase()}${part.slice(1)}`)
    .join("");
}

function callStepTitle(call: string) {
  const method = call.split(".").pop() || call;
  const exact: Record<string, string> = {
    exists: "检查缓存产物是否存在",
    read_json: "读取已生成产物",
    write_json: "写入分析产物",
    get_record: "读取仓库记录",
    get_repo_path: "定位仓库路径",
    build_code_map: "构建代码地图",
    summarize_file: "提取文件能力摘要",
    symbols_from_summaries: "生成符号索引",
    build_project_logic: "构建项目逻辑档案",
    exclude_generated_paths: "过滤生成目录",
    generate_full_report: "生成完整报告",
    create_analysis_job: "创建异步分析任务",
    run_analysis: "执行分析任务",
    retrieve_context: "检索相关代码上下文",
    trace_dir: "定位 Trace 目录",
    record: "记录调用轨迹",
    usage_from_response: "统计 Token 消耗",
    validate_config: "验证配置",
    update_runtime_config: "更新运行配置",
  };
  if (exact[method]) return exact[method];
  if (method.startsWith("get_")) return `读取${humanizeToken(method.slice(4))}`;
  if (method.startsWith("build_")) return `构建${humanizeToken(method.slice(6))}`;
  if (method.startsWith("create_")) return `创建${humanizeToken(method.slice(7))}`;
  if (method.startsWith("generate_")) return `生成${humanizeToken(method.slice(9))}`;
  if (method.startsWith("read_")) return `读取${humanizeToken(method.slice(5))}`;
  if (method.startsWith("update_")) return `更新${humanizeToken(method.slice(7))}`;
  if (method.startsWith("validate_")) return `验证${humanizeToken(method.slice(9))}`;
  return humanizeToken(method);
}

function humanizeToken(value: string) {
  const words: Record<string, string> = {
    repo: "仓库",
    repository: "仓库",
    code: "代码",
    map: "地图",
    project: "项目",
    logic: "逻辑",
    file: "文件",
    summary: "摘要",
    report: "报告",
    config: "配置",
    workflow: "工作流",
    job: "任务",
    trace: "轨迹",
    context: "上下文",
    record: "记录",
    artifact: "产物",
    generated: "生成内容",
    paths: "路径",
  };
  return value
    .split("_")
    .filter(Boolean)
    .map((part) => words[part] || part)
    .join("");
}

function stepDetail(call: string) {
  return callStepTitle(call) === call ? "" : call;
}

function businessStages(capability: Capability | undefined) {
  if (!capability) return [];
  const calls = callNames(capability);
  const buckets = [
    {
      id: "cache",
      title: "检查已有结果",
      detail: "优先复用已经生成的缓存或分析产物。",
      test: (call: string) => /(exists|read_json|artifact|manifest)/i.test(call),
    },
    {
      id: "load",
      title: "读取仓库上下文",
      detail: "拿到仓库记录、路径、配置或运行所需状态。",
      test: (call: string) => /(get_record|get_repo_path|list_records|get_config|repo_service)/i.test(call),
    },
    {
      id: "compute",
      title: coreStageTitle(capability),
      detail: "执行这个功能真正负责的核心分析或生成逻辑。",
      test: (call: string) => /(build_|generate_|analyze|retrieve|run_|create_|chat|detect|summarize)/i.test(call),
    },
    {
      id: "cleanup",
      title: "整理可展示结果",
      detail: "过滤生成目录、转换语言、补齐前端需要的结构。",
      test: (call: string) => /(exclude|localize|symbols_from|filter|enrich|merge)/i.test(call),
    },
    {
      id: "persist",
      title: "记录或写入产物",
      detail: "保存报告、Trace、任务状态或本地 artifact。",
      test: (call: string) => /(write|save|record|persist|add|trace|usage)/i.test(call),
    },
  ];
  const stages = buckets
    .map((bucket) => {
      const evidence = calls.filter(bucket.test);
      return evidence.length ? { ...bucket, evidence: evidence.slice(0, 4) } : null;
    })
    .filter(Boolean) as Array<{ id: string; title: string; detail: string; evidence: string[] }>;
  if (!stages.length) {
    stages.push({
      id: "local",
      title: "执行本地处理",
      detail: featureLabel(capability) || "执行函数体中的局部逻辑。",
      evidence: calls.slice(0, 4),
    });
  }
  return stages.slice(0, 5);
}

function coreStageTitle(capability: Capability) {
  const group = featureGroup(capability);
  const mapping: Record<string, string> = {
    仓库分析: "分析仓库结构",
    分析工作流: "编排分析任务",
    代码地图: "生成代码地图",
    项目逻辑: "生成项目逻辑档案",
    智能问答: "检索证据并生成回答",
    报告产物: "生成报告内容",
    配置管理: "读取或更新配置",
    监控追踪: "整理调用轨迹",
    文件检索: "查找文件或符号",
  };
  return mapping[group] || "执行核心处理";
}

function dependencyServices(capability: Capability) {
  return (capability.file.imports || [])
    .filter((item: string) => item.startsWith("app.services."))
    .map((item: string) => item.split(".").pop() || item);
}

function sourceLabel(source: string) {
  const labels: Record<string, string> = {
    path: "路径参数",
    body: "请求体",
    dependency: "依赖注入",
    request: "请求对象",
    argument: "函数参数",
  };
  return labels[source] || source;
}

function confidenceLabel(capability: Capability | undefined) {
  const confidence = contractOf(capability).confidence;
  if (confidence === "high") return "高可信";
  if (confidence === "medium") return "中可信";
  if (confidence === "low") return "低可信";
  return "兼容推断";
}

function featureOf(capability: Capability | undefined) {
  return contractOf(capability).feature || {};
}

function featureGroup(capability: Capability) {
  return featureOf(capability).domain || inferFeatureGroup(capability);
}

function featureLabel(capability: Capability) {
  return featureOf(capability).label || capability.item.role || capability.item.name;
}

function capabilityTitle(capability: Capability) {
  const exact: Record<string, string> = {
    list_repos: "列出仓库",
    analyze_repo: "分析仓库",
    analyze_repo_workflow: "执行完整分析",
    create_analyze_workflow_job: "创建分析任务",
    get_analyze_workflow_job: "查询任务进度",
    get_repo_tree: "读取目录树",
    get_structure: "生成结构图",
    get_code_map: "生成代码地图",
    get_project_logic: "生成项目逻辑",
    get_symbols: "返回符号索引",
    get_artifacts: "读取分析产物",
    get_workflow_run: "读取工作流记录",
    get_file_summary: "读取文件摘要",
    chat: "回答仓库问题",
    generate_report: "生成报告",
    get_config: "读取配置",
    update_config: "更新配置",
    validate_config: "验证配置",
    list_llm_traces: "查看 LLM Trace",
  };
  if (exact[capability.item.name]) return exact[capability.item.name];
  return callStepTitle(capability.item.name);
}

function featureLayer(capability: Capability) {
  return featureOf(capability).layer || flowLayer(capability);
}

function inferFeatureGroup(capability: Capability) {
  const text = [
    capability.item.name,
    capability.file.path,
    capability.file.value,
    capability.item.role,
    decorators(capability).join(" "),
    rawCallNames(capability).join(" "),
  ]
    .join(" ")
    .toLowerCase();
  const rules: Array<[string, string[]]> = [
    ["分析工作流", ["workflow", "job", "analysis_workflow"]],
    ["仓库分析", ["analyze", "repo_service", "tech_stack", "structure"]],
    ["代码地图", ["code_map", "codemap", "symbols", "file_summary", "summarize_file"]],
    ["项目逻辑", ["project_logic", "logic", "runtime_flow"]],
    ["智能问答", ["chat", "question", "answer", "agent"]],
    ["报告产物", ["report", "artifact", "manifest"]],
    ["配置管理", ["config", "settings", "validate"]],
    ["监控追踪", ["trace", "llm_trace", "token", "usage"]],
    ["文件检索", ["read_file", "search", "find_file", "repo_tree"]],
    ["系统入口", ["health", "lifespan", "middleware", "static"]],
  ];
  return rules.find(([, tokens]) => tokens.some((token) => text.includes(token)))?.[0] || "通用支撑";
}

function flowLayer(capability: Capability) {
  if (capability.file.module === "API") return "入口/API";
  if (capability.file.module === "Agent") return "智能体编排";
  if (capability.file.module === "Tool") return "工具能力";
  if (capability.file.module === "Service") return "服务处理";
  if (capability.file.module === "Storage" || capability.file.module === "Schema") return "数据支撑";
  if (capability.file.module === "Frontend") return "界面交互";
  return capability.file.module || "其他";
}

function importanceScore(capability: Capability) {
  const moduleScores: Record<string, number> = { API: 90, Agent: 82, Tool: 78, Service: 75, Entry: 68 };
  const contract = contractOf(capability);
  return (
    (moduleScores[capability.file.module] || 40) +
    (contract.trigger?.kind === "http_route" ? 25 : 0) +
    (contract.confidence === "high" ? 12 : 0) +
    callNames(capability).length
  );
}

function compact(text: string, max = 44) {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

function node(id: string, label: string, layer: string, x: number, y: number, type = "default") {
  return {
    id,
    type,
    position: { x, y },
    sourcePosition: Position.Right,
    targetPosition: Position.Left,
    data: { label },
    class: `flow-node ${layer}`,
  };
}

function edge(id: string, source: string, target: string, label = "") {
  return {
    id,
    source,
    target,
    label,
    animated: false,
    markerEnd: MarkerType.ArrowClosed,
    class: "flow-edge",
  };
}

function buildGraph(capability: Capability | undefined, mode: string) {
  if (!capability) return { nodes: [], edges: [] };
  const nodes: any[] = [];
  const edges: any[] = [];
  const inputs = inputOf(capability).slice(0, 5);
  const rawCalls = callNames(capability);
  const calls = rawCalls.slice(0, 5);
  const hiddenCallCount = Math.max(0, rawCalls.length - calls.length);
  const dependencies = dependencyCallNames(capability);
  const processSummary = processOf(capability)
    .filter((item: string) => !item.startsWith("调用：") && !item.startsWith("依赖服务："))
    .slice(0, 2);
  const outputs = outputOf(capability).slice(0, 4);
  const effects = sideEffectsOf(capability).slice(0, 3);

  nodes.push(node("trigger", `触发入口\n${compact(triggerOf(capability), 54)}`, "trigger", 0, 80));
  nodes.push(
    node(
      "capability",
      `当前功能\n${compact(capabilityTitle(capability), 44)}\n${compact(capability.item.name, 42)}`,
      "capability",
      300,
      80,
    ),
  );
  edges.push(edge("trigger-capability", "trigger", "capability", "触发"));

  inputs.forEach((item: string, index: number) => {
    const id = `input-${index}`;
    nodes.push(node(id, `输入\n${compact(item, 46)}`, "input", 0, 210 + index * 92));
    edges.push(edge(`${id}-capability`, id, "capability"));
  });

  if (dependencies.length) {
    nodes.push(node("dependencies", `依赖资源\n${compact(dependencies.join("、"), 58)}`, "dependency", 300, 270));
    edges.push(edge("dependencies-capability", "dependencies", "capability", "依赖"));
  }

  if (mode === "business") {
    const stages = businessStages(capability);
    stages.forEach((item, index) => {
      const id = `stage-${index}`;
      nodes.push(
        node(
          id,
          `步骤 ${index + 1}\n${compact(item.title, 44)}\n${compact(item.detail, 54)}`,
          "stage",
          650 + index * 260,
          index % 2 === 0 ? 70 : 245,
        ),
      );
      edges.push(edge(index === 0 ? `capability-${id}` : `stage-${index - 1}-${id}`, index === 0 ? "capability" : `stage-${index - 1}`, id));
    });
    const outputSource = stages.length ? `stage-${stages.length - 1}` : "capability";
    outputs.slice(0, 2).forEach((item: string, index: number) => {
      const id = `output-${index}`;
      nodes.push(node(id, `交付结果\n${compact(outputTitle(item), 58)}`, "output", 650 + Math.max(stages.length, 1) * 260, 80 + index * 140));
      edges.push(edge(`${outputSource}-${id}`, outputSource, id, "返回"));
    });
    effects.slice(0, 2).forEach((item: string, index: number) => {
      const id = `effect-${index}`;
      nodes.push(node(id, `影响\n${compact(item, 54)}`, "effect", 650 + Math.max(stages.length, 1) * 260, 380 + index * 120));
      edges.push(edge(`capability-${id}`, "capability", id, "影响"));
    });
    return { nodes, edges };
  }

  processSummary.forEach((item: string, index: number) => {
    const id = `summary-${index}`;
    nodes.push(node(id, `职责\n${compact(item, 58)}`, "process", 620, 30 + index * 100));
    edges.push(edge(index === 0 ? "capability-summary" : `summary-${index - 1}-${id}`, index === 0 ? "capability" : `summary-${index - 1}`, id));
  });

  const processStart = processSummary.length ? `summary-${processSummary.length - 1}` : "capability";
  calls.forEach((item: string, index: number) => {
    const id = `process-${index}`;
    const detail = stepDetail(item);
    nodes.push(
      node(
        id,
        `阶段 ${index + 1}\n${compact(callStepTitle(item), 42)}${detail ? `\n${compact(detail, 44)}` : ""}`,
        "process",
        620,
        230 + index * 96,
      ),
    );
    edges.push(edge(index === 0 ? `${processStart}-${id}` : `process-${index - 1}-${id}`, index === 0 ? processStart : `process-${index - 1}`, id));
  });

  let outputSource = calls.length ? `process-${calls.length - 1}` : processStart;
  if (hiddenCallCount) {
    nodes.push(node("more-calls", `更多步骤\n还有 ${hiddenCallCount} 个底层调用\n右侧详情查看`, "more", 620, 230 + calls.length * 96));
    edges.push(edge(`${outputSource}-more-calls`, outputSource, "more-calls"));
    outputSource = "more-calls";
  }
  outputs.forEach((item: string, index: number) => {
    const id = `output-${index}`;
    nodes.push(node(id, `输出\n${compact(item, 58)}`, "output", 980, 80 + index * 110));
    edges.push(edge(`${outputSource}-${id}`, outputSource, id, "返回"));
  });

  effects.forEach((item: string, index: number) => {
    const id = `effect-${index}`;
    nodes.push(node(id, `影响\n${compact(item, 50)}`, "effect", 980, 430 + index * 92));
    edges.push(edge(`capability-${id}`, "capability", id, "副作用"));
  });

  return { nodes, edges };
}

function selectCapability(capability: Capability) {
  selectedCapabilityId.value = capability.id;
}

function onNodeClick(event: any) {
  if (event?.node?.id === "capability" && selectedCapability.value) {
    selectedCapabilityId.value = selectedCapability.value.id;
  }
}

function selectInitialCapability() {
  if (!filteredCapabilities.value.some((capability) => capability.id === selectedCapabilityId.value)) {
    selectedCapabilityId.value = filteredCapabilities.value[0]?.id || "";
  }
}

function focusGraph() {
  leftCollapsed.value = true;
  rightCollapsed.value = true;
}

function showPanels() {
  leftCollapsed.value = false;
  rightCollapsed.value = false;
}

watch([() => props.files, search, featureFilter], selectInitialCapability, { immediate: true });
</script>

<template>
  <div class="function-flow">
    <div class="flow-head">
      <div>
        <strong>全局功能流</strong>
        <span>按功能而不是按文件查看：触发入口、输入、处理调用、输出和副作用。</span>
      </div>
      <div class="flow-head-stats">
        <span>{{ featureOptions.length }} 功能域</span>
        <span>{{ capabilities.length }} 功能</span>
        <span>{{ confidenceLabel(selectedCapability) }}</span>
      </div>
    </div>

    <div class="flow-toolbar">
      <el-input v-model="search" clearable placeholder="搜索功能、路径、输入、调用或返回" />
      <el-select v-model="featureFilter" clearable placeholder="功能分类">
        <el-option v-for="item in featureOptions" :key="item" :label="item" :value="item" />
      </el-select>
      <el-segmented
        v-model="graphMode"
        class="graph-mode-switch"
        :options="[
          { label: '业务流', value: 'business' },
          { label: '调用证据', value: 'calls' },
        ]"
      />
      <el-button-group>
        <el-button @click="leftCollapsed = !leftCollapsed">{{ leftCollapsed ? "显示列表" : "隐藏列表" }}</el-button>
        <el-button @click="rightCollapsed = !rightCollapsed">{{ rightCollapsed ? "显示详情" : "隐藏详情" }}</el-button>
        <el-button type="primary" plain @click="focusGraph">聚焦图</el-button>
        <el-button plain @click="showPanels">三栏</el-button>
      </el-button-group>
    </div>

    <div class="flow-workbench" :style="workbenchStyle">
      <aside class="capability-rail" :class="{ collapsed: leftCollapsed }">
        <button
          v-for="capability in filteredCapabilities"
          :key="capability.id"
          type="button"
          :class="{ active: selectedCapability?.id === capability.id }"
          @click="selectCapability(capability)"
        >
          <span>{{ featureGroup(capability) }} · {{ featureLayer(capability) }}</span>
          <strong>{{ capabilityTitle(capability) }}</strong>
          <small>{{ featureLabel(capability) }}</small>
          <small>{{ capability.item.name }} · 第 {{ capability.item.line }} 行</small>
        </button>
      </aside>

      <main class="graph-panel">
        <VueFlow
          :nodes="graphNodes"
          :edges="graphEdges"
          :min-zoom="0.35"
          :max-zoom="1.4"
          fit-view-on-init
          @node-click="onNodeClick"
        >
          <Background pattern-color="#d7deea" :gap="18" />
          <Controls />
        </VueFlow>
      </main>

      <aside v-if="selectedCapability" class="detail-panel" :class="{ collapsed: rightCollapsed }">
        <div class="detail-tags">
          <el-tag type="primary" effect="plain">{{ featureGroup(selectedCapability) }}</el-tag>
          <el-tag type="info" effect="plain">{{ featureLayer(selectedCapability) }}</el-tag>
        </div>
        <h3>{{ signature(selectedCapability) }}</h3>
        <p>{{ featureLabel(selectedCapability) }}</p>

        <dl>
          <dt>所在位置</dt>
          <dd>{{ selectedCapability.file.path }} · 第 {{ selectedCapability.item.line }} 行</dd>
          <dt>功能分类</dt>
          <dd>{{ featureGroup(selectedCapability) }} / {{ featureLayer(selectedCapability) }}</dd>
          <dt>触发来源</dt>
          <dd>{{ triggerOf(selectedCapability) }}</dd>
          <dt>输入</dt>
          <dd>
            <ul>
              <li v-for="item in inputOf(selectedCapability)" :key="item">{{ item }}</li>
            </ul>
          </dd>
          <dt>处理调用</dt>
          <dd>
            <ul>
              <li v-for="item in processOf(selectedCapability)" :key="item">{{ item }}</li>
            </ul>
          </dd>
          <dt>输出</dt>
          <dd>
            <ul>
              <li v-for="item in outputOf(selectedCapability)" :key="item">{{ item }}</li>
            </ul>
          </dd>
          <dt v-if="sideEffectsOf(selectedCapability).length">副作用</dt>
          <dd v-if="sideEffectsOf(selectedCapability).length">
            <ul>
              <li v-for="item in sideEffectsOf(selectedCapability)" :key="item">{{ item }}</li>
            </ul>
          </dd>
        </dl>

        <div v-if="relatedCapabilities.length" class="related-box">
          <strong>关联功能</strong>
          <button v-for="item in relatedCapabilities" :key="item.id" type="button" @click="selectCapability(item)">
            {{ item.item.name }}
          </button>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.function-flow {
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  overflow: hidden;
}

.flow-head,
.flow-toolbar {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid #edf1f7;
  padding: 10px 14px;
}

.flow-head > div:first-child {
  display: grid;
  gap: 4px;
}

.flow-head span,
.capability-rail small,
.detail-panel p {
  color: var(--muted);
}

.flow-head-stats {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.flow-head-stats span {
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #f8fafc;
  padding: 4px 10px;
  white-space: nowrap;
}

.flow-toolbar {
  align-items: center;
  flex-wrap: wrap;
}

.flow-toolbar .el-select {
  max-width: 220px;
}

.flow-toolbar .el-input {
  min-width: 320px;
  flex: 1;
}

.graph-mode-switch {
  flex: 0 0 auto;
}

.flow-workbench {
  display: grid;
  grid-template-columns: 270px minmax(760px, 1fr) 300px;
  min-height: min(760px, calc(100vh - 330px));
  transition: grid-template-columns 0.18s ease;
}

.capability-rail {
  display: grid;
  align-content: start;
  gap: 8px;
  max-height: min(760px, calc(100vh - 330px));
  overflow: auto;
  border-right: 1px solid var(--line);
  background: #f8fafc;
  padding: 12px;
}

.capability-rail.collapsed,
.detail-panel.collapsed {
  width: 0;
  min-width: 0;
  padding: 0;
  border: 0;
  overflow: hidden;
}

.capability-rail button {
  display: grid;
  gap: 4px;
  border: 1px solid #d8deea;
  border-radius: 8px;
  background: #ffffff;
  cursor: pointer;
  padding: 10px 11px;
  text-align: left;
}

.capability-rail button:hover,
.capability-rail button.active {
  border-color: #1f6feb;
  box-shadow: 0 8px 20px rgba(31, 111, 235, 0.12);
}

.capability-rail span {
  color: #1f6feb;
  font-size: 12px;
  font-weight: 700;
}

.capability-rail strong,
.capability-rail small {
  overflow-wrap: anywhere;
}

.graph-panel {
  min-height: min(760px, calc(100vh - 330px));
  border-right: 1px solid var(--line);
  background: #f6f8fb;
  min-width: 0;
}

.graph-panel :deep(.vue-flow) {
  width: 100%;
  height: min(760px, calc(100vh - 330px));
  min-height: 560px;
}

.graph-panel :deep(.flow-node) {
  width: 190px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: #ffffff;
  color: #1f2937;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
  font-size: 12px;
  font-weight: 700;
  line-height: 1.35;
  padding: 10px;
  white-space: pre-line;
}

.graph-panel :deep(.trigger) {
  border-color: #60a5fa;
  background: #eff6ff;
}

.graph-panel :deep(.input) {
  border-color: #93c5fd;
  background: #f0f9ff;
}

.graph-panel :deep(.capability) {
  width: 230px;
  border-color: #2563eb;
  background: #ffffff;
}

.graph-panel :deep(.dependency) {
  border-color: #c4b5fd;
  background: #f5f3ff;
}

.graph-panel :deep(.process) {
  border-color: #a7f3d0;
  background: #f0fdf4;
}

.graph-panel :deep(.stage) {
  width: 220px;
  border-color: #86efac;
  background: #f0fdf4;
  line-height: 1.45;
}

.graph-panel :deep(.output) {
  border-color: #fcd34d;
  background: #fffbeb;
}

.graph-panel :deep(.effect) {
  border-color: #fda4af;
  background: #fff1f2;
}

.graph-panel :deep(.more) {
  border-color: #cbd5e1;
  background: #f8fafc;
}

.graph-panel :deep(.vue-flow__edge-path) {
  stroke: #94a3b8;
  stroke-width: 1.8;
}

.detail-panel {
  max-height: min(760px, calc(100vh - 330px));
  overflow: auto;
  padding: 12px;
}

.detail-panel h3 {
  margin: 10px 0 8px;
  overflow-wrap: anywhere;
}

.detail-panel p {
  margin: 0 0 14px;
  line-height: 1.7;
}

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.detail-panel dl {
  display: grid;
  gap: 8px;
  margin: 0;
}

.detail-panel dt {
  color: #0f172a;
  font-weight: 800;
}

.detail-panel dd {
  margin: 0;
  border: 1px solid #e5eaf2;
  border-radius: 8px;
  background: #f8fafc;
  padding: 10px;
  overflow-wrap: anywhere;
}

.detail-panel ul {
  margin: 0;
  padding-left: 18px;
}

.detail-panel li + li {
  margin-top: 6px;
}

.related-box {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  border-top: 1px solid #edf1f7;
  margin-top: 14px;
  padding-top: 14px;
}

.related-box strong {
  flex-basis: 100%;
}

.related-box button {
  border: 1px solid #bfdbfe;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  cursor: pointer;
  padding: 5px 10px;
}

@media (max-width: 1180px) {
  .flow-workbench {
    grid-template-columns: 1fr;
  }

  .capability-rail,
  .detail-panel {
    max-height: 320px;
    border-right: 0;
    border-bottom: 1px solid var(--line);
  }

  .graph-panel {
    border-right: 0;
  }
}

@media (max-width: 760px) {
  .flow-head,
  .flow-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .flow-toolbar .el-select {
    max-width: none;
    width: 100%;
  }
}
</style>
