/* 前端主控脚本：管理页面状态、仓库分析流程、结构图、代码地图、问答、报告和运行配置交互。 */

// 页面级状态：记录当前仓库、结构视图、代码地图和正在轮询的后台任务。
const state = {
  mode: "local",
  lang: localStorage.getItem("ui_lang") || "zh-CN",
  repoId: "",
  codeMap: null,
  projectLogic: null,
  structure: null,
  structureView: "tree",
  activeJobId: "",
  jobPollTimer: null,
};

// DOM 元素缓存：集中查询页面节点，避免后续逻辑重复访问 DOM。
const els = {
  healthStatus: document.querySelector("#healthStatus"),
  capabilityStrip: document.querySelector("#capabilityStrip"),
  repoInput: document.querySelector("#repoInput"),
  repoInputLabel: document.querySelector("#repoInputLabel"),
  repoHint: document.querySelector("#repoHint"),
  repoSelect: document.querySelector("#repoSelect"),
  activeRepo: document.querySelector("#activeRepo"),
  overviewMetrics: document.querySelector("#overviewMetrics"),
  artifactSummary: document.querySelector("#artifactSummary"),
  analysisOutput: document.querySelector("#analysisOutput"),
  codeMapMetrics: document.querySelector("#codeMapMetrics"),
  codeMapOutput: document.querySelector("#codeMapOutput"),
  projectLogicOutput: document.querySelector("#projectLogicOutput"),
  structureOutput: document.querySelector("#structureOutput"),
  structureInspector: document.querySelector("#structureInspector"),
  codeSearchInput: document.querySelector("#codeSearchInput"),
  moduleFilter: document.querySelector("#moduleFilter"),
  questionInput: document.querySelector("#questionInput"),
  answerOutput: document.querySelector("#answerOutput"),
  chatWorkflowOutput: document.querySelector("#chatWorkflowOutput"),
  reportOutput: document.querySelector("#reportOutput"),
  jobStatusOutput: document.querySelector("#jobStatusOutput"),
  llmTraceOutput: document.querySelector("#llmTraceOutput"),
  traceChatOutput: document.querySelector("#traceChatOutput"),
  configOutput: document.querySelector("#configOutput"),
  configStatusGrid: document.querySelector("#configStatusGrid"),
  providerPresetSelect: document.querySelector("#providerPresetSelect"),
  embeddingPresetSelect: document.querySelector("#embeddingPresetSelect"),
  llmApiKeyInput: document.querySelector("#llmApiKeyInput"),
  llmBaseUrlInput: document.querySelector("#llmBaseUrlInput"),
  llmModelInput: document.querySelector("#llmModelInput"),
  embeddingApiKeyInput: document.querySelector("#embeddingApiKeyInput"),
  embeddingBaseUrlInput: document.querySelector("#embeddingBaseUrlInput"),
  embeddingModelInput: document.querySelector("#embeddingModelInput"),
  repoBaseDirInput: document.querySelector("#repoBaseDirInput"),
  vectorBaseDirInput: document.querySelector("#vectorBaseDirInput"),
  reportBaseDirInput: document.querySelector("#reportBaseDirInput"),
  artifactBaseDirInput: document.querySelector("#artifactBaseDirInput"),
  databaseUrlInput: document.querySelector("#databaseUrlInput"),
  maxFileSizeInput: document.querySelector("#maxFileSizeInput"),
  workflowPromptInput: document.querySelector("#workflowPromptInput"),
  workflowTemperatureInput: document.querySelector("#workflowTemperatureInput"),
  workflowDisabledToolsInput: document.querySelector("#workflowDisabledToolsInput"),
  workflowRoutesInput: document.querySelector("#workflowRoutesInput"),
  analyzeBtn: document.querySelector("#analyzeBtn"),
  loadStructureBtn: document.querySelector("#loadStructureBtn"),
  loadCodeMapBtn: document.querySelector("#loadCodeMapBtn"),
  loadProjectLogicBtn: document.querySelector("#loadProjectLogicBtn"),
  askBtn: document.querySelector("#askBtn"),
  reportBtn: document.querySelector("#reportBtn"),
  refreshTracesBtn: document.querySelector("#refreshTracesBtn"),
  refreshTraceChatBtn: document.querySelector("#refreshTraceChatBtn"),
  validateConfigBtn: document.querySelector("#validateConfigBtn"),
  saveConfigBtn: document.querySelector("#saveConfigBtn"),
  saveValidateConfigBtn: document.querySelector("#saveValidateConfigBtn"),
  reloadWorkflowConfigBtn: document.querySelector("#reloadWorkflowConfigBtn"),
  saveWorkflowConfigBtn: document.querySelector("#saveWorkflowConfigBtn"),
  refreshReposBtn: document.querySelector("#refreshReposBtn"),
  modeButtons: document.querySelectorAll("[data-mode]"),
  langButtons: document.querySelectorAll("[data-lang]"),
  tabButtons: document.querySelectorAll("[data-tab]"),
  tabPages: document.querySelectorAll(".tab-page"),
  structureViewButtons: document.querySelectorAll("[data-structure-view]"),
};

// 中英文界面字典：所有静态 UI 文案和主要动态提示都从这里读取。
const i18n = {
  "zh-CN": {
    appSubtitle: "输入 GitHub 地址或本地路径，自动分析仓库结构、技术栈、文件职责、类方法价值和项目报告。",
    healthChecking: "检查中...",
    capBasic: "基础分析模式",
    capClone: "仓库拉取",
    capScan: "目录扫描",
    capTech: "技术栈识别",
    capCodeMap: "代码价值地图",
    capReport: "报告生成",
    repository: "仓库",
    localPath: "本地路径",
    githubUrl: "GitHub 地址",
    localRepoPath: "本地仓库路径",
    githubRepoUrl: "GitHub 仓库地址",
    analyze: "分析",
    analyzing: "分析中...",
    localHint: "使用当前项目路径可快速演示。",
    githubHint: "需要已安装 Git，且仓库地址可访问。",
    knownRepos: "已分析仓库",
    refresh: "刷新",
    mode: "模式",
    modeHint: "当前为基础分析模式：文件、类、方法说明来自 AST、命名规则、目录分层和装饰器识别。",
    overview: "总览",
    structure: "结构",
    codeMap: "代码地图",
    projectLogic: "项目逻辑",
    ask: "问答",
    report: "报告",
    config: "配置",
    monitor: "监控",
    llmChat: "LLM 对话",
    noRepoSelected: "未选择仓库",
    activeRepo: "当前仓库：{repo}",
    overviewEmpty: "当前没有激活仓库。请从已分析仓库中选择，或输入路径/URL 后点击分析。",
    projectStructure: "项目结构",
    loadStructure: "加载结构",
    structureHint: "结构图基于目录层级、文件路径、模块规则和代码符号静态生成，不依赖 LLM。",
    directoryTree: "目录树",
    moduleGraph: "模块图",
    structureEmpty: "分析仓库后，再加载结构视图。",
    inspector: "检查器",
    inspectorHint: "选择目录、文件或模块，查看它在项目中的职责。",
    codeValueMap: "代码价值地图",
    loadCodeMap: "加载代码地图",
    searchPlaceholder: "搜索文件、类、方法...",
    allModules: "全部模块",
    codeMapEmpty: "分析仓库后，再加载代码地图。",
    loadLogic: "加载逻辑",
    projectLogicEmpty: "分析仓库后，再加载项目逻辑图。",
    send: "发送",
    defaultQuestion: "这个项目用了哪些技术栈？",
    answersHere: "回答会显示在这里。",
    workflowDebugEmpty: "提问后可查看完整智能体工作流、提示词、工具调用、证据流和失败点。",
    generate: "生成",
    reportHere: "生成的报告预览会显示在这里。",
    llmConfig: "LLM 与 Embedding 配置",
    validate: "验证",
    save: "保存",
    saveValidate: "保存并验证",
    configHint: "配置会写入本地 .env，并立即刷新后端运行时配置。验证会发送最小 OpenAI-compatible 请求。",
    providerPreset: "供应商预设",
    embeddingPreset: "Embedding 预设",
    custom: "自定义",
    chatModel: "聊天模型",
    embeddingModel: "向量模型",
    apiKey: "API Key",
    baseUrl: "Base URL",
    modelLabel: "模型",
    leaveUnchanged: "不修改则留空",
    localStorage: "本地存储",
    repoBaseDir: "仓库目录",
    vectorBaseDir: "向量目录",
    reportBaseDir: "报告目录",
    artifactBaseDir: "产物目录",
    databaseUrl: "数据库 URL",
    maxFileSize: "最大文件字节数",
    workflowDebugTools: "工作流调试与工具",
    systemPrompt: "系统提示词",
    temperature: "温度",
    disabledTools: "禁用工具",
    taskRoutes: "任务路由 JSON",
    reloadWorkflowConfig: "重新加载工作流配置",
    saveWorkflowConfig: "保存工作流配置",
    configOutputHint: "在这里加载或保存运行时配置。",
    runTrace: "运行状态与 LLM 轨迹",
    refreshTraces: "刷新轨迹",
    currentWorkflowJob: "当前工作流任务",
    noActiveJob: "没有活动中的工作流任务。",
    llmConversations: "LLM 调用记录",
    noTracesLoaded: "尚未加载 LLM 轨迹。",
    llmChatTrace: "LLM 对话轨迹",
    noLlmConversations: "尚未加载 LLM 对话。",
    selectRepo: "选择一个已分析仓库",
    noAnalyzedRepos: "没有已分析仓库",
    aiEnhanced: "AI 增强",
    basicAnalysis: "基础分析",
    llmReady: "LLM 已就绪",
    llmOptional: "LLM 可选",
    ragReady: "RAG 已就绪",
    ragOptional: "RAG 可选",
    files: "文件",
    classes: "类",
    functions: "函数/方法",
    languages: "语言",
    backendFrameworks: "后端框架",
    middleware: "中间件",
    treeItems: "目录节点",
    taskType: "任务类型",
    tools: "工具",
    references: "引用",
    none: "无",
    input: "输入",
    output: "输出",
    expectedOutput: "期望输出",
    summary: "摘要",
    error: "错误",
    messages: "消息",
    request: "请求",
    response: "响应",
    expandCollapse: "展开/收起",
    llmReply: "LLM 回复",
    systemInput: "System 输入",
    userInput: "User 输入",
    errorInfo: "错误信息",
    workflowStep: "流程环节",
    technicalStage: "技术阶段",
    traceType: "Trace 类型",
    messageRole: "消息角色",
    repo: "仓库",
    task: "任务",
    prompt: "提示词",
    reply: "回复",
    source: "来源",
    readingArchive: "文件阅读档案",
    runtimeFlow: "运行脉络",
    relationClues: "关系线索",
    evidence: "证据",
    runtimeRole: "运行职责",
    confidence: "置信度",
    understandingSource: "理解来源",
    noOverview: "没有生成总览。",
    noRelationEdges: "没有推断出关系线索。",
    line: "第 {line} 行",
    noRole: "没有推断出职责。",
    noSymbols: "没有发现类或函数符号。",
    noClasses: "没有发现类。",
    noFunctions: "没有发现顶层函数。",
    visibleFiles: "当前显示",
    moduleOverview: "模块分布",
    classifierEvidence: "分类依据",
    symbolSections: "符号结构",
    classesAndMethods: "类与方法",
    topLevelFunctions: "顶层函数",
    imports: "导入",
    noImports: "没有记录导入。",
    methodCount: "{count} 个方法",
    whatItDoes: "它做什么",
    whenToRead: "什么时候看",
    keyEntries: "关键入口",
    dependsOn: "依赖服务",
    keyMethods: "关键方法",
    classKind: "类",
    methodKind: "方法",
    functionKind: "函数",
    noKeyEntries: "没有明显入口。",
    noMethodDetails: "没有方法明细。",
    noDependencies: "没有明显服务依赖。",
    analysisStatus: "分析状态",
    analysisStatusHelp: "completed 表示仓库扫描、技术栈、代码地图、报告流程已结束",
    workflowSteps: "执行步骤",
    workflowStepsHelp: "一次分析 workflow 包含仓库准备、扫描、技术识别、代码解析、报告等节点",
    vectorIndex: "向量索引",
    vectorIndexHelp: "用于 RAG 检索；未配置 Embedding 时会跳过，不影响基础分析",
    localArtifacts: "本地产物",
    localArtifactsHelp: "分析结果写入 data/artifacts，报告写入 data/reports",
    currentRepo: "当前仓库",
    runId: "本次分析 ID",
    artifactDir: "产物目录",
    nextSuggestion: "下一步建议",
    loadingSavedOverview: "正在加载已保存的分析总览...",
    noSavedOverview: "这个仓库还没有已保存的工作流总览。",
    rerunAnalyze: "请重新运行分析来生成 manifest 和工作流详情。",
    completed: "已完成",
    running: "运行中",
    failed: "失败",
    queued: "排队中",
    unknown: "未知",
    built: "已建立",
    notConfigured: "未配置",
    nextWithoutEmbedding: "可以先看 Structure / Code Map / Report；如需 RAG 检索，再到 Config 配置 Embedding。",
    nextWithIndex: "建议查看 Structure 理解目录，再看 Code Map 判断核心文件和类方法价值。",
    currentSituation: "当前情况",
    repoBasicDonePrefix: "仓库",
    repoBasicDoneSuffix: "已完成基础分析。",
    indexNotConfiguredExplain: "向量索引显示“未配置”，原因是还没有配置 Embedding API；这只影响 RAG 语义检索，不影响目录结构、技术栈、代码价值地图和报告。",
    indexStatusExplain: "向量索引状态为：{status}。",
    workflowStepDetails: "Workflow 每一步做了什么",
    step: "步骤",
    status: "状态",
    duration: "耗时",
    purpose: "作用",
    result: "结果",
    generatedLocalFiles: "生成了哪些本地文件",
    artifact: "产物",
    usage: "用途",
    path: "路径",
    rawWorkflowJson: "Debug: 原始 workflow JSON",
    treeNodeCount: "目录树节点: {count}",
    detectedDimensions: "识别维度: {values}",
    fileSymbolCount: "文件: {files}，符号: {symbols}",
    indexStatusOutput: "索引状态: {status}",
    reportPathOutput: "报告: {path}",
    analysisArtifact: "分析产物",
    analysisStartedHelp: "新的分析任务已经创建，旧结果已清空",
    monitorStepsHelp: "Monitor 会实时显示 repo_prepare、scan_tree、build_code_map 等步骤",
    jobId: "任务 ID",
    jobIdHelp: "用于在 Monitor 中追踪本次执行",
    inputSource: "输入来源",
    currentAction: "当前动作",
    reanalyzing: "正在重新分析",
    viewProgress: "查看进度",
    progress: "进度",
    currentStep: "当前步骤",
    nextSteps: "后续步骤",
    workflowCallFlow: "后端流程调用链",
    pending: "待执行",
    quickActions: "快捷入口",
    openStructure: "查看结构",
    openCodeMap: "查看代码地图",
    openProjectLogic: "查看项目逻辑",
    openReport: "生成报告",
    autoMonitor: "已自动切换到 Monitor，完成后会回到 Overview。",
    newAnalysisStarted: "新的分析已开始。",
    previousCleared: "本次运行已清空旧总览。",
    enterRepoFirst: "请先输入本地路径或 GitHub 地址。",
    creatingAnalysisJob: "正在创建分析任务...",
    analyzeFailed: "分析失败：{message}",
    jobPollingFailed: "任务轮询失败：{message}",
    longRunningJobHint: "如果当前步骤是 repo_prepare 且输入为 GitHub URL，通常是在等待 git clone/网络响应，或正在扫描大型仓库。",
    jobQueued: "任务已排队，正在等待第一个工作流节点...",
    elapsed: "已耗时",
    nodes: "节点",
    workflowNode: "工作流节点。",
    noWorkflowDebug: "后端没有返回工作流调试数据。",
    noImpactSummary: "没有影响说明。",
    noChatLlmCall: "本次回答没有调用聊天 LLM，可能是确定性回答，或因证据不足被阻断。",
    traceLoadFailed: "轨迹加载失败：{message}",
    noLlmTracesYet: "还没有 LLM 轨迹。请先验证配置或提问。",
    stageChatAnswer: "回答生成",
    stageCodeMapClassification: "代码地图分类",
    stageProjectLogic: "项目逻辑理解",
    stageConfigValidation: "聊天模型验证",
    stageEmbeddingValidation: "向量模型验证",
    stageEmbedding: "RAG 向量调用",
    stageModelCall: "模型调用",
    selectOrAnalyzeFirst: "请先分析或选择一个仓库。",
    buildingStructure: "正在生成项目结构...",
    structureFailed: "结构加载失败：{message}",
    directory: "目录",
    file: "文件",
    representativeFiles: "代表文件",
    supportingModule: "辅助项目模块。",
    buildingCodeMap: "正在生成代码价值地图...",
    codeMapFailed: "代码地图加载失败：{message}",
    noFilesMatched: "没有文件匹配当前筛选条件。",
    understandingProjectLogic: "正在理解项目逻辑...",
    projectLogicFailed: "项目逻辑加载失败：{message}",
    enterQuestionFirst: "请先输入问题。",
    asking: "正在提问...",
    runningAgentWorkflow: "正在运行智能体工作流...",
    chatFailed: "问答失败：{message}",
    workflowFailedBeforeDebug: "工作流在返回调试数据前失败：{message}",
    generatingReport: "正在生成报告...",
    reportFailed: "报告生成失败：{message}",
    configured: "已配置",
    configLoadFailed: "配置加载失败：{message}",
    chatNotConfiguredDetail: "未配置。聊天将使用确定性的本地证据。",
    embeddingNotConfiguredDetail: "未配置。RAG/向量检索已禁用。",
    configSaveFailed: "配置保存失败：{message}",
    chatValidation: "聊天模型验证",
    embeddingValidation: "向量模型验证",
    configValidationFailed: "配置验证失败：{message}",
    workflowConfigSaveFailed: "工作流配置保存失败：{message}",
    workflowConfigLoadFailed: "工作流配置加载失败：{message}",
    repoLoadFailed: "仓库列表加载失败：{message}",
    lineCount: "{lines} 行 | {classes} 个类 | {functions} 个顶层函数",
    filesUnit: "{count} 个文件",
    classesUnit: "{count} 个类",
    functionsUnit: "{count} 个函数/方法",
  },
  "en-US": {
    appSubtitle: "Enter a GitHub URL or local path to analyze repository structure, stack, file roles, class/method value, and reports.",
    healthChecking: "Checking...",
    capBasic: "Basic analysis",
    capClone: "Repository fetch",
    capScan: "Directory scan",
    capTech: "Stack detection",
    capCodeMap: "Code value map",
    capReport: "Report generation",
    repository: "Repository",
    localPath: "Local Path",
    githubUrl: "GitHub URL",
    localRepoPath: "Local repository path",
    githubRepoUrl: "GitHub repository URL",
    analyze: "Analyze",
    analyzing: "Analyzing...",
    localHint: "Use this project path for a quick demo.",
    githubHint: "Git must be installed and the repository must be reachable.",
    knownRepos: "Known Repos",
    refresh: "Refresh",
    mode: "Mode",
    modeHint: "Basic analysis mode: file, class, and method descriptions come from AST, naming rules, directory layers, and decorators.",
    overview: "Overview",
    structure: "Structure",
    codeMap: "Code Map",
    projectLogic: "Project Logic",
    ask: "Ask",
    report: "Report",
    config: "Config",
    monitor: "Monitor",
    llmChat: "LLM Chat",
    noRepoSelected: "No repository selected",
    activeRepo: "Active: {repo}",
    overviewEmpty: "No repository is active. Choose a repository from Known Repos, or enter a path/URL and click Analyze.",
    projectStructure: "Project Structure",
    loadStructure: "Load Structure",
    structureHint: "The structure view is generated statically from folders, paths, module rules, and code symbols, without LLM dependency.",
    directoryTree: "Directory Tree",
    moduleGraph: "Module Graph",
    structureEmpty: "Analyze a repository, then load the structure view.",
    inspector: "Inspector",
    inspectorHint: "Select a directory, file, or module to inspect its role.",
    codeValueMap: "Code Value Map",
    loadCodeMap: "Load Code Map",
    searchPlaceholder: "Search files, classes, methods...",
    allModules: "All modules",
    codeMapEmpty: "Analyze a repository, then load the code map.",
    loadLogic: "Load Logic",
    projectLogicEmpty: "Analyze a repository, then load the project logic map.",
    send: "Send",
    defaultQuestion: "What tech stack does this project use?",
    answersHere: "Answers will appear here.",
    workflowDebugEmpty: "Ask a question to see the full agent workflow, prompt, tool calls, evidence flow, and failure point.",
    generate: "Generate",
    reportHere: "Generated report preview will appear here.",
    llmConfig: "LLM & Embedding Config",
    validate: "Validate",
    save: "Save",
    saveValidate: "Save & Validate",
    configHint: "Configuration is written to local .env and refreshes backend runtime settings immediately. Validation sends minimal OpenAI-compatible requests.",
    providerPreset: "Provider Preset",
    embeddingPreset: "Embedding Preset",
    custom: "Custom",
    chatModel: "Chat Model",
    embeddingModel: "Embedding Model",
    apiKey: "API Key",
    baseUrl: "Base URL",
    modelLabel: "Model",
    leaveUnchanged: "Leave unchanged unless editing",
    localStorage: "Local Storage",
    repoBaseDir: "Repo Base Dir",
    vectorBaseDir: "Vector Base Dir",
    reportBaseDir: "Report Base Dir",
    artifactBaseDir: "Artifact Base Dir",
    databaseUrl: "Database URL",
    maxFileSize: "Max File Size Bytes",
    workflowDebugTools: "Workflow Debug & Tools",
    systemPrompt: "System Prompt",
    temperature: "Temperature",
    disabledTools: "Disabled Tools",
    taskRoutes: "Task Routes JSON",
    reloadWorkflowConfig: "Reload Workflow Config",
    saveWorkflowConfig: "Save Workflow Config",
    configOutputHint: "Load or save runtime configuration here.",
    runTrace: "Run Status & LLM Trace",
    refreshTraces: "Refresh Traces",
    currentWorkflowJob: "Current Workflow Job",
    noActiveJob: "No active workflow job.",
    llmConversations: "LLM Conversations",
    noTracesLoaded: "No LLM traces loaded.",
    llmChatTrace: "LLM Chat Trace",
    noLlmConversations: "No LLM conversations loaded.",
    selectRepo: "Select an analyzed repository",
    noAnalyzedRepos: "No analyzed repositories",
    aiEnhanced: "AI enhanced",
    basicAnalysis: "Basic analysis",
    llmReady: "LLM ready",
    llmOptional: "LLM optional",
    ragReady: "RAG ready",
    ragOptional: "RAG optional",
    files: "Files",
    classes: "Classes",
    functions: "Functions / methods",
    languages: "Languages",
    backendFrameworks: "Backend frameworks",
    middleware: "Middleware",
    treeItems: "Tree items",
    taskType: "Task type",
    tools: "Tools",
    references: "References",
    none: "none",
    input: "Input",
    output: "Output",
    expectedOutput: "Expected output",
    summary: "Summary",
    error: "Error",
    messages: "Messages",
    request: "Request",
    response: "Response",
    expandCollapse: "Expand/Collapse",
    llmReply: "LLM reply",
    systemInput: "System input",
    userInput: "User input",
    errorInfo: "Error",
    workflowStep: "Workflow stage",
    technicalStage: "Technical stage",
    traceType: "Trace type",
    messageRole: "Message role",
    repo: "Repository",
    task: "Task",
    prompt: "Prompt",
    reply: "Reply",
    source: "Source",
    readingArchive: "File Reading Archive",
    runtimeFlow: "Runtime Flow",
    relationClues: "Relation Clues",
    evidence: "Evidence",
    runtimeRole: "Runtime role",
    confidence: "confidence",
    understandingSource: "Understanding source",
    noOverview: "No overview generated.",
    noRelationEdges: "No relation edges inferred.",
    line: "Line {line}",
    noRole: "No role inferred.",
    noSymbols: "No class or function symbols found.",
    noClasses: "No classes found.",
    noFunctions: "No top-level functions found.",
    visibleFiles: "Visible",
    moduleOverview: "Module overview",
    classifierEvidence: "Classifier evidence",
    symbolSections: "Symbol structure",
    classesAndMethods: "Classes and methods",
    topLevelFunctions: "Top-level functions",
    imports: "Imports",
    noImports: "No imports recorded.",
    methodCount: "{count} methods",
    whatItDoes: "What it does",
    whenToRead: "When to read",
    keyEntries: "Key entries",
    dependsOn: "Depends on",
    keyMethods: "Key methods",
    classKind: "Class",
    methodKind: "Method",
    functionKind: "Function",
    noKeyEntries: "No obvious entry points.",
    noMethodDetails: "No method details.",
    noDependencies: "No obvious service dependency.",
    analysisStatus: "Analysis status",
    analysisStatusHelp: "completed means repository scan, stack detection, code map, and report workflow have finished",
    workflowSteps: "Workflow steps",
    workflowStepsHelp: "One analysis workflow includes repository preparation, tree scan, stack detection, code parsing, report generation, and related nodes",
    vectorIndex: "Vector index",
    vectorIndexHelp: "Used for RAG retrieval; skipped when Embedding is not configured, without affecting basic analysis",
    localArtifacts: "Local artifacts",
    localArtifactsHelp: "Analysis outputs are written to data/artifacts, reports to data/reports",
    currentRepo: "Current repository",
    runId: "Analysis ID",
    artifactDir: "Artifact directory",
    nextSuggestion: "Suggested next step",
    loadingSavedOverview: "Loading saved analysis overview...",
    noSavedOverview: "No saved workflow overview found for this repository.",
    rerunAnalyze: "Run Analyze again to generate manifest and workflow details.",
    completed: "Completed",
    running: "Running",
    failed: "Failed",
    queued: "Queued",
    unknown: "Unknown",
    built: "Built",
    notConfigured: "Not configured",
    nextWithoutEmbedding: "You can inspect Structure / Code Map / Report first; configure Embedding in Config if you need RAG retrieval.",
    nextWithIndex: "Start with Structure to understand directories, then inspect Code Map for core files, classes, and method value.",
    currentSituation: "Current situation",
    repoBasicDonePrefix: "Repository",
    repoBasicDoneSuffix: "has completed basic analysis.",
    indexNotConfiguredExplain: "The vector index is not configured because no Embedding API is set. This only affects RAG semantic retrieval, not structure, stack detection, code value map, or report generation.",
    indexStatusExplain: "Vector index status: {status}.",
    workflowStepDetails: "What each workflow step did",
    step: "Step",
    status: "Status",
    duration: "Duration",
    purpose: "Purpose",
    result: "Result",
    generatedLocalFiles: "Generated local files",
    artifact: "Artifact",
    usage: "Usage",
    path: "Path",
    rawWorkflowJson: "Debug: raw workflow JSON",
    treeNodeCount: "Tree nodes: {count}",
    detectedDimensions: "Detected dimensions: {values}",
    fileSymbolCount: "Files: {files}, symbols: {symbols}",
    indexStatusOutput: "Index status: {status}",
    reportPathOutput: "Report: {path}",
    analysisArtifact: "Analysis artifact",
    analysisStartedHelp: "A new analysis job has been created and previous results were cleared",
    monitorStepsHelp: "Monitor shows repo_prepare, scan_tree, build_code_map, and other steps in real time",
    jobId: "Job ID",
    jobIdHelp: "Used to track this run in Monitor",
    inputSource: "Input source",
    currentAction: "Current action",
    reanalyzing: "Re-analyzing",
    viewProgress: "Progress",
    progress: "Progress",
    currentStep: "Current step",
    nextSteps: "Next steps",
    workflowCallFlow: "Backend workflow call chain",
    pending: "Pending",
    quickActions: "Quick actions",
    openStructure: "Open Structure",
    openCodeMap: "Open Code Map",
    openProjectLogic: "Open Project Logic",
    openReport: "Generate Report",
    autoMonitor: "Automatically switched to Monitor; it will return to Overview when finished.",
    newAnalysisStarted: "New analysis started.",
    previousCleared: "The previous overview has been cleared for this run.",
    enterRepoFirst: "Enter a local path or GitHub URL first.",
    creatingAnalysisJob: "Creating analysis job...",
    analyzeFailed: "Analyze failed: {message}",
    jobPollingFailed: "Job polling failed: {message}",
    longRunningJobHint: "If this is repo_prepare with a GitHub URL, it is usually waiting for git clone/network or scanning a large repository.",
    jobQueued: "Job queued. Waiting for first workflow node...",
    elapsed: "elapsed",
    nodes: "nodes",
    workflowNode: "Workflow node.",
    noWorkflowDebug: "No workflow debug data returned.",
    noImpactSummary: "No impact summary.",
    noChatLlmCall: "This answer did not call the chat LLM. It may be deterministic or blocked by insufficient evidence.",
    traceLoadFailed: "Trace load failed: {message}",
    noLlmTracesYet: "No LLM traces yet. Validate config or ask a question.",
    stageChatAnswer: "Answer generation",
    stageCodeMapClassification: "Code map classification",
    stageProjectLogic: "Project logic understanding",
    stageConfigValidation: "Chat model validation",
    stageEmbeddingValidation: "Embedding model validation",
    stageEmbedding: "RAG embedding call",
    stageModelCall: "Model call",
    selectOrAnalyzeFirst: "Analyze or select a repository first.",
    buildingStructure: "Building project structure...",
    structureFailed: "Structure failed: {message}",
    directory: "Directory",
    file: "File",
    representativeFiles: "Representative files",
    supportingModule: "Supporting project module.",
    buildingCodeMap: "Building code value map...",
    codeMapFailed: "Code map failed: {message}",
    noFilesMatched: "No files matched the current filter.",
    understandingProjectLogic: "Understanding project logic...",
    projectLogicFailed: "Project logic failed: {message}",
    enterQuestionFirst: "Enter a question first.",
    asking: "Asking...",
    runningAgentWorkflow: "Running agent workflow...",
    chatFailed: "Chat failed: {message}",
    workflowFailedBeforeDebug: "Workflow failed before debug data was returned: {message}",
    generatingReport: "Generating report...",
    reportFailed: "Report failed: {message}",
    configured: "Configured",
    configLoadFailed: "Config load failed: {message}",
    chatNotConfiguredDetail: "Not configured. Chat uses deterministic local evidence.",
    embeddingNotConfiguredDetail: "Not configured. RAG/vector retrieval is disabled.",
    configSaveFailed: "Config save failed: {message}",
    chatValidation: "Chat validation",
    embeddingValidation: "Embedding validation",
    configValidationFailed: "Config validation failed: {message}",
    workflowConfigSaveFailed: "Workflow config save failed: {message}",
    workflowConfigLoadFailed: "Workflow config load failed: {message}",
    repoLoadFailed: "Could not load repositories: {message}",
    lineCount: "{lines} lines | {classes} classes | {functions} top-level functions",
    filesUnit: "{count} files",
    classesUnit: "{count} classes",
    functionsUnit: "{count} functions/methods",
  },
};

// 翻译函数：支持简单变量替换，缺失 key 时回退到英文或 key 本身。
function t(key, values = {}) {
  const dictionary = i18n[state.lang] || i18n["zh-CN"];
  const template = dictionary[key] || i18n["en-US"][key] || key;
  return template.replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
}

// 静态文案刷新：语言切换时统一更新标题、按钮、标签、占位符和空状态。
function applyLanguage() {
  document.documentElement.lang = state.lang;
  document.querySelector(".topbar p").textContent = t("appSubtitle");
  if (!els.healthStatus.textContent || els.healthStatus.textContent === "Checking..." || els.healthStatus.textContent === "检查中...") {
    els.healthStatus.textContent = t("healthChecking");
  }
  const capabilityKeys = ["capBasic", "capClone", "capScan", "capTech", "capCodeMap", "capReport"];
  [...els.capabilityStrip.querySelectorAll("span")].forEach((item, index) => {
    item.textContent = t(capabilityKeys[index]);
  });
  const textSelectors = [
    [".sidebar .panel:nth-child(1) h2", "repository"],
    ["[data-mode='local']", "localPath"],
    ["[data-mode='github']", "githubUrl"],
    ["#analyzeBtn", "analyze"],
    [".sidebar .panel:nth-child(2) h2", "knownRepos"],
    ["#refreshReposBtn", "refresh"],
    [".sidebar .panel:nth-child(3) h2", "mode"],
    ["#modeHint", "modeHint"],
    ["[data-tab='overview']", "overview"],
    ["[data-tab='structure']", "structure"],
    ["[data-tab='codeMap']", "codeMap"],
    ["[data-tab='projectLogic']", "projectLogic"],
    ["[data-tab='ask']", "ask"],
    ["[data-tab='report']", "report"],
    ["[data-tab='config']", "config"],
    ["[data-tab='monitor']", "monitor"],
    ["[data-tab='llmChat']", "llmChat"],
    ["#overviewPage h2", "overview"],
    ["#structurePage h2", "projectStructure"],
    ["#loadStructureBtn", "loadStructure"],
    ["#structurePage .hint", "structureHint"],
    ["[data-structure-view='tree']", "directoryTree"],
    ["[data-structure-view='graph']", "moduleGraph"],
    ["#structureInspector h3", "inspector"],
    ["#codeMapPage h2", "codeValueMap"],
    ["#loadCodeMapBtn", "loadCodeMap"],
    ["#projectLogicPage h2", "projectLogic"],
    ["#loadProjectLogicBtn", "loadLogic"],
    ["#askPage h2", "ask"],
    ["#askBtn", "send"],
    ["#reportPage h2", "report"],
    ["#reportBtn", "generate"],
    ["#configPage h2", "llmConfig"],
    ["#validateConfigBtn", "validate"],
    ["#saveConfigBtn", "save"],
    ["#saveValidateConfigBtn", "saveValidate"],
    ["#configPage > .panel > .hint", "configHint"],
    ["#reloadWorkflowConfigBtn", "reloadWorkflowConfig"],
    ["#saveWorkflowConfigBtn", "saveWorkflowConfig"],
    ["#monitorPage h2", "runTrace"],
    ["#refreshTracesBtn", "refreshTraces"],
    ["#monitorPage .status-layout section:nth-child(1) h3", "currentWorkflowJob"],
    ["#monitorPage .status-layout section:nth-child(2) h3", "llmConversations"],
    ["#llmChatPage h2", "llmChatTrace"],
    ["#refreshTraceChatBtn", "refresh"],
  ];
  for (const [selector, key] of textSelectors) {
    const element = document.querySelector(selector);
    if (element) element.textContent = t(key);
  }
  const labels = [
    ["#providerPresetSelect", "providerPreset"],
    ["#embeddingPresetSelect", "embeddingPreset"],
    ["#llmApiKeyInput", "apiKey"],
    ["#llmBaseUrlInput", "baseUrl"],
    ["#llmModelInput", "modelLabel"],
    ["#embeddingApiKeyInput", "apiKey"],
    ["#embeddingBaseUrlInput", "baseUrl"],
    ["#embeddingModelInput", "modelLabel"],
    ["#repoBaseDirInput", "repoBaseDir"],
    ["#vectorBaseDirInput", "vectorBaseDir"],
    ["#reportBaseDirInput", "reportBaseDir"],
    ["#artifactBaseDirInput", "artifactBaseDir"],
    ["#databaseUrlInput", "databaseUrl"],
    ["#maxFileSizeInput", "maxFileSize"],
    ["#workflowPromptInput", "systemPrompt"],
    ["#workflowTemperatureInput", "temperature"],
    ["#workflowDisabledToolsInput", "disabledTools"],
    ["#workflowRoutesInput", "taskRoutes"],
  ];
  for (const [selector, key] of labels) {
    const input = document.querySelector(selector);
    const label = input?.closest("label");
    if (label && label.firstChild) label.firstChild.textContent = t(key);
  }
  document.querySelector("#configPage .config-card:nth-child(1) h3").textContent = t("chatModel");
  document.querySelector("#configPage .config-card:nth-child(2) h3").textContent = t("embeddingModel");
  document.querySelector("#configPage .config-card:nth-child(3) h3").textContent = t("localStorage");
  document.querySelector("#configPage .config-card:nth-child(4) h3").textContent = t("workflowDebugTools");
  els.codeSearchInput.placeholder = t("searchPlaceholder");
  els.llmApiKeyInput.placeholder = t("leaveUnchanged");
  els.embeddingApiKeyInput.placeholder = t("leaveUnchanged");
  const providerCustom = els.providerPresetSelect.querySelector('option[value=""]');
  const embeddingCustom = els.embeddingPresetSelect.querySelector('option[value=""]');
  if (providerCustom) providerCustom.textContent = t("custom");
  if (embeddingCustom) embeddingCustom.textContent = t("custom");
  if (["这个项目用了哪些技术栈？", "What tech stack does this project use?"].includes(els.questionInput.value.trim())) {
    els.questionInput.value = t("defaultQuestion");
  }
  if (els.answerOutput.textContent === "Answers will appear here." || els.answerOutput.textContent === "回答会显示在这里。") {
    setOutput(els.answerOutput, t("answersHere"));
  }
  if (
    els.reportOutput.textContent === "Generated report preview will appear here." ||
    els.reportOutput.textContent === "生成的报告预览会显示在这里。"
  ) {
    setOutput(els.reportOutput, t("reportHere"));
  }
  if (
    els.configOutput.textContent === "Load or save runtime configuration here." ||
    els.configOutput.textContent === "在这里加载或保存运行时配置。"
  ) {
    setOutput(els.configOutput, t("configOutputHint"));
  }
  if (els.jobStatusOutput.querySelector(".empty")) {
    els.jobStatusOutput.innerHTML = `<div class="empty">${escapeHtml(t("noActiveJob"))}</div>`;
  }
  if (els.llmTraceOutput.querySelector(".empty")) {
    els.llmTraceOutput.innerHTML = `<div class="empty">${escapeHtml(t("noTracesLoaded"))}</div>`;
  }
  if (els.traceChatOutput.querySelector(".empty")) {
    els.traceChatOutput.innerHTML = `<div class="empty">${escapeHtml(t("noLlmConversations"))}</div>`;
  }
  setMode(state.mode, false);
  refreshLanguageSensitiveViews();
  for (const button of els.langButtons) {
    button.classList.toggle("active", button.dataset.lang === state.lang);
  }
}

// 语言切换后，重新渲染已缓存的数据视图，保证动态文案也随之变化。
function refreshLanguageSensitiveViews() {
  if (state.repoId) {
    els.activeRepo.textContent = t("activeRepo", { repo: state.repoId });
  } else {
    els.activeRepo.textContent = t("noRepoSelected");
  }
  if (state.codeMap) renderCodeMap();
  if (state.projectLogic) renderProjectLogic();
  if (state.structure) renderStructure();
}

// 状态切换逻辑：保存语言偏好并刷新当前界面。
function setLanguage(lang) {
  state.lang = i18n[lang] ? lang : "zh-CN";
  localStorage.setItem("ui_lang", state.lang);
  applyLanguage();
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function projectPathHint() {
  return "C:\\code\\PythonProject\\code-agent";
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function setOutput(element, value) {
  element.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function metric(label, value) {
  return `<div class="metric"><strong>${escapeHtml(value)}</strong><span>${escapeHtml(label)}</span></div>`;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function metricWithHelp(label, value, help) {
  return `
    <div class="metric">
      <strong>${escapeHtml(value)}</strong>
      <span>${escapeHtml(label)}</span>
      <small>${escapeHtml(help)}</small>
    </div>
  `;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function statusCard(title, ok, detail) {
  return `
    <div class="config-status ${ok ? "ok" : "warn"}">
      <strong>${escapeHtml(title)}</strong>
      <div>${escapeHtml(detail)}</div>
    </div>
  `;
}

// 格式化逻辑：将时间、时长或文本转换为稳定的展示形式。
function formatDuration(ms) {
  const value = Number(ms || 0);
  if (value < 1000) return `${value} ms`;
  const seconds = Math.floor(value / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return `${minutes}m ${rest}s`;
}

// 格式化逻辑：将时间、时长或文本转换为稳定的展示形式。
function formatTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

// 格式化逻辑：将时间、时长或文本转换为稳定的展示形式。
function runningDuration(startedAt) {
  if (!startedAt) return 0;
  const started = new Date(startedAt).getTime();
  if (Number.isNaN(started)) return 0;
  return Math.max(0, Date.now() - started);
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function jsonBlock(title, value) {
  if (
    value === undefined ||
    value === null ||
    value === "" ||
    (Array.isArray(value) && !value.length) ||
    (typeof value === "object" && !Array.isArray(value) && !Object.keys(value).length)
  ) {
    return "";
  }
  return `
    <h4>${escapeHtml(title)}</h4>
    <pre class="trace-body">${escapeHtml(JSON.stringify(value, null, 2))}</pre>
  `;
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadHealth() {
  try {
    const health = await window.api.health();
    const mode = health.llm_configured || health.embedding_configured ? t("aiEnhanced") : t("basicAnalysis");
    const llm = health.llm_configured ? t("llmReady") : t("llmOptional");
    const embedding = health.embedding_configured ? t("ragReady") : t("ragOptional");
    els.healthStatus.textContent = `${mode} | Python ${health.python} | ${llm} | ${embedding}`;
    els.healthStatus.className = health.embedding_configured && health.llm_configured ? "status ok" : "status warn";
  } catch (error) {
    els.healthStatus.textContent = error.message;
    els.healthStatus.className = "status warn";
  }
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadRepos(selectedRepoId = state.repoId) {
  const repos = await window.api.listRepos();
  els.repoSelect.innerHTML = "";
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = repos.length ? t("selectRepo") : t("noAnalyzedRepos");
  els.repoSelect.append(placeholder);
  if (!repos.length) {
    if (state.repoId) {
      clearActiveRepo();
    }
    return;
  }
  let hasSelectedRepo = false;
  for (const repo of repos) {
    const option = document.createElement("option");
    option.value = repo.repo_id;
    option.textContent = `${repo.name} | ${repo.repo_id}`;
    option.dataset.path = repo.path;
    els.repoSelect.append(option);
    if (repo.repo_id === selectedRepoId) {
      hasSelectedRepo = true;
    }
  }
  if (selectedRepoId && hasSelectedRepo) {
    els.repoSelect.value = selectedRepoId;
  } else {
    els.repoSelect.value = "";
    if (state.repoId && !hasSelectedRepo) {
      clearActiveRepo();
    }
  }
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function clearActiveRepo() {
  state.repoId = "";
  state.codeMap = null;
  state.projectLogic = null;
  state.structure = null;
  els.repoSelect.value = "";
  els.activeRepo.textContent = t("noRepoSelected");
  els.overviewMetrics.innerHTML = "";
  els.artifactSummary.classList.remove("visible");
  els.artifactSummary.innerHTML = "";
  els.analysisOutput.innerHTML = `
    <div class="empty">
      ${escapeHtml(t("overviewEmpty"))}
    </div>
  `;
  els.codeMapMetrics.innerHTML = "";
  els.codeMapOutput.innerHTML = `<div class="empty">${escapeHtml(t("codeMapEmpty"))}</div>`;
  els.projectLogicOutput.innerHTML = `<div class="empty">${escapeHtml(t("projectLogicEmpty"))}</div>`;
  els.structureOutput.innerHTML = `<div class="empty">${escapeHtml(t("structureEmpty"))}</div>`;
  els.structureInspector.innerHTML = `<h3>${escapeHtml(t("inspector"))}</h3><p>${escapeHtml(t("noRepoSelected"))}</p>`;
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function selectRepo(repoId, loadSavedOverview = true) {
  if (!repoId) {
    clearActiveRepo();
    return;
  }
  state.repoId = repoId;
  state.codeMap = null;
  state.projectLogic = null;
  state.structure = null;
  els.repoSelect.value = repoId;
  els.activeRepo.textContent = repoId ? t("activeRepo", { repo: repoId }) : t("noRepoSelected");
  els.artifactSummary.classList.remove("visible");
  els.artifactSummary.innerHTML = "";
  els.codeMapMetrics.innerHTML = "";
  els.codeMapOutput.innerHTML = `<div class="empty">${escapeHtml(t("codeMapEmpty"))}</div>`;
  els.structureOutput.innerHTML = `<div class="empty">${escapeHtml(t("structureEmpty"))}</div>`;
  els.structureInspector.innerHTML = `<h3>${escapeHtml(t("inspector"))}</h3><p>${escapeHtml(t("inspectorHint"))}</p>`;
  if (loadSavedOverview) {
    loadRepoOverview(repoId);
  }
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function setMode(mode, resetInput = true) {
  state.mode = mode;
  for (const button of els.modeButtons) {
    button.classList.toggle("active", button.dataset.mode === mode);
  }
  if (mode === "local") {
    els.repoInputLabel.textContent = t("localRepoPath");
    if (resetInput) els.repoInput.value = projectPathHint();
    els.repoHint.textContent = t("localHint");
  } else {
    els.repoInputLabel.textContent = t("githubRepoUrl");
    if (resetInput) els.repoInput.value = "https://github.com/tiangolo/fastapi";
    els.repoHint.textContent = t("githubHint");
  }
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function setTab(tab) {
  for (const button of els.tabButtons) {
    button.classList.toggle("active", button.dataset.tab === tab);
  }
  for (const page of els.tabPages) {
    page.classList.toggle("active", page.id === `${tab}Page`);
  }
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderOverview(result) {
  const tech = result.tech_stack || {};
  const languageCount = (tech.languages || []).length;
  const backendCount = (tech.backend_frameworks || []).length;
  const middlewareCount = (tech.middleware || []).length;
  els.overviewMetrics.innerHTML =
    metric(t("languages"), languageCount) +
    metric(t("backendFrameworks"), backendCount) +
    metric(t("middleware"), middlewareCount) +
    metric(t("treeItems"), result.tree_summary.length);
  setOutput(els.analysisOutput, {
    repo_id: result.repo_id,
    name: result.name,
    source: result.source,
    path: result.path,
    tech_stack: result.tech_stack,
    tree_summary: result.tree_summary,
  });
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderWorkflowOverview(result) {
  const manifest = result.artifact_manifest || {};
  const summary = manifest.summary || {};
  const artifacts = manifest.artifacts || {};
  const nodes = result.nodes || [];
  const indexStatus = summary.index_status || "unknown";
  els.overviewMetrics.innerHTML =
    metricWithHelp(t("analysisStatus"), explainWorkflowStatus(result.status), t("analysisStatusHelp")) +
    metricWithHelp(t("workflowSteps"), nodes.length, t("workflowStepsHelp")) +
    metricWithHelp(t("vectorIndex"), explainIndexStatus(indexStatus), t("vectorIndexHelp")) +
    metricWithHelp(t("localArtifacts"), Object.keys(artifacts).length, t("localArtifactsHelp"));
  els.artifactSummary.classList.add("visible");
  els.artifactSummary.innerHTML = `
    <div class="summary-grid">
      <div><strong>${escapeHtml(t("currentRepo"))}</strong><br>${escapeHtml(result.repo_id)}</div>
      <div><strong>${escapeHtml(t("runId"))}</strong><br>${escapeHtml(result.run_id)}</div>
      <div><strong>${escapeHtml(t("artifactDir"))}</strong><br>${escapeHtml(manifest.artifact_dir || "")}</div>
      <div><strong>${escapeHtml(t("nextSuggestion"))}</strong><br>${escapeHtml(nextOverviewAction(indexStatus))}</div>
    </div>
    ${renderQuickActions(indexStatus)}
  `;
  els.analysisOutput.innerHTML = renderReadableWorkflow(result, manifest, indexStatus);
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadRepoOverview(repoId) {
  els.analysisOutput.innerHTML = `<div class="empty">${escapeHtml(t("loadingSavedOverview"))}</div>`;
  try {
    const artifactResponse = await window.api.artifacts(repoId);
    const manifest = artifactResponse.manifest || {};
    const runId = manifest.run_id;
    let nodes = [];
    let status = manifest.summary?.analysis_status || "completed";
    if (runId) {
      const runResponse = await window.api.workflowRun(repoId, runId);
      const workflowRun = runResponse.workflow_run || {};
      nodes = workflowRun.nodes || [];
      status = workflowRun.status || status;
    }
    renderWorkflowOverview({
      repo_id: repoId,
      run_id: runId || "",
      status,
      artifact_manifest: manifest,
      nodes,
    });
  } catch (error) {
    els.artifactSummary.classList.remove("visible");
    els.overviewMetrics.innerHTML = "";
    els.analysisOutput.innerHTML = `
      <div class="empty">
        ${escapeHtml(t("noSavedOverview"))}<br>
        ${escapeHtml(t("rerunAnalyze"))}<br>
        ${escapeHtml(error.message)}
      </div>
    `;
  }
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function explainWorkflowStatus(status) {
  const labels = {
    completed: t("completed"),
    running: t("running"),
    failed: t("failed"),
    queued: t("queued"),
    pending: t("pending"),
  };
  return labels[status] || status || t("unknown");
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function explainIndexStatus(status) {
  const labels = {
    completed: t("built"),
    not_configured: t("notConfigured"),
    failed: t("failed"),
    unknown: t("unknown"),
  };
  return labels[status] || status || t("unknown");
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function nextOverviewAction(indexStatus) {
  if (indexStatus === "not_configured") {
    return t("nextWithoutEmbedding");
  }
  return t("nextWithIndex");
}

// 渲染逻辑：提供分析完成后的高频功能入口，减少用户在页签中来回寻找。
function renderQuickActions(indexStatus) {
  const actions = [
    ["structure", "structure", t("openStructure")],
    ["codeMap", "codeMap", t("openCodeMap")],
    ["projectLogic", "projectLogic", t("openProjectLogic")],
    ["report", "report", t("openReport")],
  ];
  const indexBadge =
    indexStatus === "not_configured"
      ? `<span class="quick-action-note">${escapeHtml(t("embeddingNotConfiguredDetail"))}</span>`
      : "";
  return `
    <div class="quick-actions" role="group" aria-label="${escapeHtml(t("quickActions"))}">
      <strong>${escapeHtml(t("quickActions"))}</strong>
      ${actions
        .map(
          ([tab, load, label]) =>
            `<button type="button" data-open-tab="${escapeHtml(tab)}" data-load-view="${escapeHtml(load)}">${escapeHtml(
              label,
            )}</button>`,
        )
        .join("")}
      ${indexBadge}
    </div>
  `;
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderReadableWorkflow(result, manifest, indexStatus) {
  const artifacts = manifest.artifacts || {};
  const nodes = result.nodes || [];
  const nodeRows = nodes
    .map((node) => {
      const purpose = node.detail?.purpose || "-";
      const status = explainWorkflowStatus(node.status);
      const duration = formatDuration(node.duration_ms || 0);
      const outputText = summarizeNodeOutput(node);
      return `
        <tr>
          <td><strong>${escapeHtml(node.name)}</strong></td>
          <td><span class="badge ${escapeHtml(node.status)}">${escapeHtml(status)}</span></td>
          <td>${escapeHtml(duration)}</td>
          <td>${escapeHtml(purpose)}</td>
          <td>${escapeHtml(outputText)}</td>
        </tr>
      `;
    })
    .join("");
  const artifactRows = Object.entries(artifacts)
    .map(
      ([name, path]) => `
        <tr>
          <td><strong>${escapeHtml(name)}</strong></td>
          <td>${escapeHtml(describeArtifact(name))}</td>
          <td><code>${escapeHtml(path)}</code></td>
        </tr>
      `,
    )
    .join("");
  return `
    <section class="readable-section">
      <h3>${escapeHtml(t("currentSituation"))}</h3>
      <p>
        ${escapeHtml(t("repoBasicDonePrefix"))} <strong>${escapeHtml(result.repo_id)}</strong> ${escapeHtml(t("repoBasicDoneSuffix"))}
        ${indexStatus === "not_configured"
          ? escapeHtml(t("indexNotConfiguredExplain"))
          : escapeHtml(t("indexStatusExplain", { status: explainIndexStatus(indexStatus) }))}
      </p>
    </section>
    <section class="readable-section">
      <h3>${escapeHtml(t("workflowStepDetails"))}</h3>
      <div class="table-wrap">
        <table class="detail-table">
          <thead>
            <tr><th>${escapeHtml(t("step"))}</th><th>${escapeHtml(t("status"))}</th><th>${escapeHtml(t("duration"))}</th><th>${escapeHtml(t("purpose"))}</th><th>${escapeHtml(t("result"))}</th></tr>
          </thead>
          <tbody>${nodeRows}</tbody>
        </table>
      </div>
    </section>
    <section class="readable-section">
      <h3>${escapeHtml(t("generatedLocalFiles"))}</h3>
      <div class="table-wrap">
        <table class="detail-table">
          <thead>
            <tr><th>${escapeHtml(t("artifact"))}</th><th>${escapeHtml(t("usage"))}</th><th>${escapeHtml(t("path"))}</th></tr>
          </thead>
          <tbody>${artifactRows}</tbody>
        </table>
      </div>
    </section>
    <details class="debug-json">
      <summary>${escapeHtml(t("rawWorkflowJson"))}</summary>
      <pre class="trace-body">${escapeHtml(
        JSON.stringify(
          {
            repo_id: result.repo_id,
            run_id: result.run_id,
            status: result.status,
            artifacts,
            nodes,
          },
          null,
          2,
        ),
      )}</pre>
    </details>
  `;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function summarizeNodeOutput(node) {
  const outputs = node.outputs || node.summary || {};
  if (outputs.repo_id && outputs.path) return `${outputs.repo_id} -> ${outputs.path}`;
  if (outputs.tree_count !== undefined) return t("treeNodeCount", { count: outputs.tree_count });
  if (outputs.tech_stack_keys) return t("detectedDimensions", { values: outputs.tech_stack_keys.join(", ") });
  if (outputs.files_count !== undefined || outputs.symbols_count !== undefined) {
    return t("fileSymbolCount", { files: outputs.files_count ?? "-", symbols: outputs.symbols_count ?? "-" });
  }
  if (outputs.index_status) return t("indexStatusOutput", { status: explainIndexStatus(outputs.index_status) });
  if (outputs.report_path) return t("reportPathOutput", { path: outputs.report_path });
  if (outputs.workflow_run) return `workflow run: ${outputs.workflow_run}`;
  return Object.keys(outputs).length ? JSON.stringify(outputs) : "-";
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function describeArtifact(name) {
  const descriptions = {
    repo_tree: "目录树、核心目录、架构线索",
    tech_stack: "语言、框架、数据库、中间件、部署方式",
    code_map: "文件、类、函数/方法的职责和价值说明",
    symbols: "可搜索的类、函数、方法索引",
    vector_index: "RAG 检索索引状态；Embedding 未配置时记录跳过原因",
    workflow_run: "本次分析每个节点的执行记录",
  };
  const enDescriptions = {
    repo_tree: "Directory tree, core folders, architecture clues",
    tech_stack: "Languages, frameworks, databases, middleware, deployment",
    code_map: "File, class, function/method responsibilities and value",
    symbols: "Searchable class, function, and method index",
    vector_index: "RAG retrieval index status; records skip reason when Embedding is not configured",
    workflow_run: "Execution record for every workflow node in this analysis",
    project_logic: "Project runtime logic, file reading notes, and relation clues",
  };
  return (state.lang === "en-US" ? enDescriptions[name] : descriptions[name]) || t("analysisArtifact");
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderAnalysisStarted(job, sourceValue) {
  els.overviewMetrics.innerHTML =
    metricWithHelp(t("analysisStatus"), t("running"), t("analysisStartedHelp")) +
    metricWithHelp(t("workflowSteps"), "0", t("monitorStepsHelp")) +
    metricWithHelp(t("jobId"), job.job_id.slice(0, 8), t("jobIdHelp")) +
    metricWithHelp(t("inputSource"), state.mode === "local" ? t("localPath") : t("githubUrl"), sourceValue);
  els.artifactSummary.classList.add("visible");
  els.artifactSummary.innerHTML = `
    <div class="summary-grid">
      <div><strong>${escapeHtml(t("currentAction"))}</strong><br>${escapeHtml(t("reanalyzing"))}</div>
      <div><strong>Job ID</strong><br>${escapeHtml(job.job_id)}</div>
      <div><strong>${escapeHtml(t("input"))}</strong><br>${escapeHtml(sourceValue)}</div>
      <div><strong>${escapeHtml(t("viewProgress"))}</strong><br>${escapeHtml(t("autoMonitor"))}</div>
    </div>
  `;
  els.analysisOutput.innerHTML = `
    <div class="empty">
      ${escapeHtml(t("newAnalysisStarted"))}<br>
      ${escapeHtml(t("previousCleared"))}<br>
      Job ID: ${escapeHtml(job.job_id)}
    </div>
  `;
}

// 分析触发逻辑：根据输入的本地路径或 GitHub URL 创建后台分析任务。
async function analyzeRepo() {
  const value = els.repoInput.value.trim();
  if (!value) {
    setOutput(els.analysisOutput, t("enterRepoFirst"));
    return;
  }
  els.analyzeBtn.disabled = true;
  els.analyzeBtn.textContent = t("analyzing");
  els.overviewMetrics.innerHTML = "";
  els.artifactSummary.classList.remove("visible");
  els.artifactSummary.innerHTML = "";
  els.analysisOutput.innerHTML = `<div class="empty">${escapeHtml(t("creatingAnalysisJob"))}</div>`;
  try {
    const payload = state.mode === "local" ? { local_path: value } : { repo_url: value };
    const job = await window.api.createAnalyzeJob(payload);
    state.activeJobId = job.job_id;
    renderAnalysisStarted(job, value);
    setTab("monitor");
    renderJobStatus(job);
    startJobPolling(job.job_id);
  } catch (error) {
    setOutput(els.analysisOutput, t("analyzeFailed", { message: error.message }));
    els.analyzeBtn.disabled = false;
    els.analyzeBtn.textContent = t("analyze");
  }
}

// 轮询逻辑：按固定间隔查询后端工作流进度，直到任务结束。
function startJobPolling(jobId) {
  if (state.jobPollTimer) {
    clearInterval(state.jobPollTimer);
  }
  state.jobPollTimer = setInterval(() => pollJob(jobId), 1000);
  pollJob(jobId);
}

// 轮询逻辑：按固定间隔查询后端工作流进度，直到任务结束。
async function pollJob(jobId) {
  try {
    const job = await window.api.job(jobId);
    renderJobStatus(job);
    if (job.status === "completed") {
      clearInterval(state.jobPollTimer);
      state.jobPollTimer = null;
      els.analyzeBtn.disabled = false;
      els.analyzeBtn.textContent = t("analyze");
      const result = job.result;
      await loadRepos(result.repo_id);
      selectRepo(result.repo_id, false);
      renderWorkflowOverview(result);
      await loadStructure();
      await loadCodeMap();
      await loadProjectLogic();
      setTab("overview");
    } else if (job.status === "failed") {
      clearInterval(state.jobPollTimer);
      state.jobPollTimer = null;
      els.analyzeBtn.disabled = false;
      els.analyzeBtn.textContent = t("analyze");
      setTab("monitor");
      setOutput(els.analysisOutput, t("analyzeFailed", { message: job.error }));
    }
  } catch (error) {
    clearInterval(state.jobPollTimer);
    state.jobPollTimer = null;
    els.analyzeBtn.disabled = false;
    els.analyzeBtn.textContent = t("analyze");
    els.jobStatusOutput.innerHTML = `<div class="empty">${escapeHtml(t("jobPollingFailed", { message: error.message }))}</div>`;
  }
}

// 渲染逻辑：展示任务总体进度、当前步骤和后续节点。
function renderJobProgress(job) {
  const progress = job.progress || {};
  const percent = Math.max(0, Math.min(100, Number(progress.percent || 0)));
  const current = job.current_node;
  const nextNodes = job.next_nodes || [];
  return `
    <section class="job-progress-panel">
      <div class="progress-head">
        <div>
          <strong>${escapeHtml(t("progress"))}</strong>
          <span>${escapeHtml(progress.completed ?? 0)} / ${escapeHtml(progress.total ?? 0)}</span>
        </div>
        <span class="badge ${escapeHtml(job.status)}">${escapeHtml(explainWorkflowStatus(job.status))}</span>
      </div>
      <div class="progress-track" aria-label="${escapeHtml(t("progress"))}" aria-valuenow="${escapeHtml(percent)}" aria-valuemin="0" aria-valuemax="100">
        <div class="progress-fill" style="width: ${escapeHtml(percent)}%"></div>
      </div>
      <div class="detail-grid progress-detail">
        <div><strong>${escapeHtml(t("currentStep"))}</strong><br>${escapeHtml(current?.title || current?.name || "-")}</div>
        <div><strong>${escapeHtml(t("nextSteps"))}</strong><br>${escapeHtml(nextNodes.length ? nextNodes.join(", ") : "-")}</div>
      </div>
    </section>
  `;
}

// 渲染逻辑：把后端分析节点渲染成完整调用链，便于定位流程卡点。
function renderCallFlow(job) {
  const flow = job.call_flow || [];
  if (!flow.length) {
    return "";
  }
  return `
    <section class="call-flow-panel">
      <h4>${escapeHtml(t("workflowCallFlow"))}</h4>
      <div class="call-flow">
        ${flow
          .map(
            (item) => `
              <div class="call-flow-step ${escapeHtml(item.status)}" title="${escapeHtml(item.purpose || "")}">
                <span>${escapeHtml(item.index)}</span>
                <strong>${escapeHtml(item.title || item.name)}</strong>
                <small>${escapeHtml(explainWorkflowStatus(item.status))}</small>
              </div>
            `,
          )
          .join("")}
      </div>
    </section>
  `;
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderJobStatus(job) {
  const nodes = job.nodes || [];
  const runningNode = nodes.find((node) => node.status === "running");
  const elapsed = job.elapsed_ms || 0;
  const stuckHint =
    runningNode && elapsed > 60000
      ? `<div class="run-warning">This step has been running for ${formatDuration(
          elapsed,
        )}. ${escapeHtml(t("longRunningJobHint"))}</div>`
      : "";
  const nodeHtml = nodes.length
    ? nodes
        .map((node, index) => renderWorkflowNode(node, index))
        .join("")
    : `<div class="empty">${escapeHtml(t("jobQueued"))}</div>`;
  els.jobStatusOutput.innerHTML = `
    ${renderJobProgress(job)}
    ${renderCallFlow(job)}
    <details class="timeline-item" open>
      <summary>
        <div class="timeline-head">
          <strong>${escapeHtml(job.type || "analysis_workflow")}</strong>
          <span class="badge ${escapeHtml(job.status)}">${escapeHtml(explainWorkflowStatus(job.status))}</span>
        </div>
        <div class="file-meta">${escapeHtml(t("elapsed"))}: ${formatDuration(elapsed)} · ${escapeHtml(t("nodes"))}: ${nodes.length}</div>
      </summary>
      <div class="detail-grid">
        <div><strong>job_id</strong><br>${escapeHtml(job.job_id)}</div>
        <div><strong>created_at</strong><br>${escapeHtml(formatTime(job.created_at))}</div>
        <div><strong>started_at</strong><br>${escapeHtml(formatTime(job.started_at))}</div>
        <div><strong>finished_at</strong><br>${escapeHtml(formatTime(job.finished_at))}</div>
        ${job.repo_id ? `<div><strong>repo_id</strong><br>${escapeHtml(job.repo_id)}</div>` : ""}
        ${job.run_id ? `<div><strong>run_id</strong><br>${escapeHtml(job.run_id)}</div>` : ""}
      </div>
      ${stuckHint}
      ${job.error ? `<div class="run-error">${escapeHtml(job.error)}</div>` : ""}
    </details>
    ${nodeHtml}
  `;
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderWorkflowNode(node, index) {
  const elapsed = node.status === "running" ? runningDuration(node.started_at) : node.duration_ms || 0;
  const purpose = node.detail?.purpose || t("workflowNode");
  const open = node.status === "running" || node.status === "failed" || index === 0 ? "open" : "";
  const hint =
    node.status === "running" && elapsed > 60000 && node.detail?.long_running_hint
      ? `<div class="run-warning">${escapeHtml(node.detail.long_running_hint)}</div>`
      : "";
  return `
    <details class="timeline-item" ${open}>
      <summary>
        <div class="timeline-head">
          <strong>${escapeHtml(node.name)}</strong>
          <span class="badge ${escapeHtml(node.status)}">${escapeHtml(explainWorkflowStatus(node.status))}</span>
        </div>
        <div class="file-meta">${escapeHtml(purpose)} · ${formatDuration(elapsed)}</div>
      </summary>
      <div class="detail-grid">
        <div><strong>started_at</strong><br>${escapeHtml(formatTime(node.started_at))}</div>
        <div><strong>finished_at</strong><br>${escapeHtml(formatTime(node.finished_at))}</div>
        <div><strong>duration</strong><br>${escapeHtml(formatDuration(elapsed))}</div>
        <div><strong>status</strong><br>${escapeHtml(node.status)}</div>
      </div>
      ${hint}
      ${jsonBlock(t("input"), node.detail?.input)}
      ${jsonBlock(t("expectedOutput"), node.detail?.expected_output)}
      ${jsonBlock(t("summary"), node.summary)}
      ${jsonBlock(t("output"), node.outputs)}
      ${node.error ? `<h4>${escapeHtml(t("error"))}</h4><pre class="trace-body">${escapeHtml(node.error)}</pre>` : ""}
    </details>
  `;
}

// 渲染逻辑：展示一次问答从 planner 到 answer_generator 的完整信息传递链路。
function renderChatWorkflow(result) {
  const workflow = result.workflow_debug || [];
  if (!workflow.length) {
    els.chatWorkflowOutput.innerHTML = `<div class="empty">${escapeHtml(t("noWorkflowDebug"))}</div>`;
    return;
  }
  const traceLine = (result.llm_trace_ids || []).length
    ? `<div class="run-warning">LLM Trace: ${(result.llm_trace_ids || []).map(escapeHtml).join(", ")}</div>`
    : `<div class="run-warning">${escapeHtml(t("noChatLlmCall"))}</div>`;
  els.chatWorkflowOutput.innerHTML = `
    <div class="workflow-summary">
      ${metric(t("taskType"), result.task_type || "-")}
      ${metric(t("tools"), (result.tools || []).join(", ") || t("none"))}
      ${metric(t("references"), (result.references || []).length)}
    </div>
    ${traceLine}
    ${workflow
      .map(
        (step, index) => `
          <details class="timeline-item" ${index === workflow.length - 1 || step.status !== "completed" ? "open" : ""}>
            <summary>
              <div class="timeline-head">
                <strong>${escapeHtml(step.node || `step_${index + 1}`)}</strong>
                <span class="badge ${escapeHtml(step.status || "completed")}">${escapeHtml(
                  step.status || "completed",
                )}</span>
              </div>
              <div class="file-meta">${escapeHtml(step.impact || t("noImpactSummary"))}</div>
            </summary>
            ${jsonBlock(t("input"), step.input || {})}
            ${jsonBlock(t("output"), step.output || {})}
            ${
              step.error
                ? `<h4>${escapeHtml(t("error"))}</h4><pre class="trace-body">${escapeHtml(step.error)}</pre>`
                : ""
            }
          </details>
        `,
      )
      .join("")}
  `;
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadLlmTraces() {
  try {
    const result = await window.api.llmTraces(50);
    renderLlmTraces(result.traces || []);
  } catch (error) {
    els.llmTraceOutput.innerHTML = `<div class="empty">${escapeHtml(t("traceLoadFailed", { message: error.message }))}</div>`;
  }
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderLlmTraces(traces) {
  if (!traces.length) {
    els.llmTraceOutput.innerHTML = `<div class="empty">${escapeHtml(t("noLlmTracesYet"))}</div>`;
    renderTraceChat([]);
    return;
  }
  els.llmTraceOutput.innerHTML = traces
    .map(
      (trace, index) => `
      <details class="trace-item" ${index === 0 ? "open" : ""}>
        <summary>
          <div class="trace-head">
            <strong>${escapeHtml(trace.type)} · ${escapeHtml(trace.model)}</strong>
            <span class="badge ${escapeHtml(trace.status)}">${escapeHtml(trace.status)}</span>
          </div>
          <div class="file-meta">${escapeHtml(formatTime(trace.created_at))} · ${formatDuration(
            trace.latency_ms,
          )}</div>
        </summary>
        <div class="detail-grid">
          <div><strong>trace_id</strong><br>${escapeHtml(trace.trace_id || "-")}</div>
          <div><strong>provider</strong><br>${escapeHtml(trace.provider || "-")}</div>
          <div><strong>base_url</strong><br>${escapeHtml(trace.base_url || "-")}</div>
          <div><strong>repo_id</strong><br>${escapeHtml(trace.repo_id || "-")}</div>
          <div><strong>task_type</strong><br>${escapeHtml(trace.task_type || "-")}</div>
          <div><strong>tools</strong><br>${escapeHtml((trace.tools || []).join(", ") || "-")}</div>
        </div>
        ${jsonBlock(t("messages"), trace.messages || [])}
        ${jsonBlock(t("request"), trace.request || {})}
        ${jsonBlock(t("response"), trace.response || {})}
        ${trace.error ? `<h4>${escapeHtml(t("error"))}</h4><pre class="trace-body">${escapeHtml(trace.error)}</pre>` : ""}
      </details>
    `,
    )
    .join("");
  renderTraceChat(traces);
}

// 渲染逻辑：把 LLM Trace 转换为类似聊天记录的可读对话流。
function renderTraceChat(traces) {
  if (!els.traceChatOutput) return;
  if (!traces.length) {
    els.traceChatOutput.innerHTML = `<div class="empty">${escapeHtml(t("noLlmConversations"))}</div>`;
    return;
  }
  els.traceChatOutput.innerHTML = traces
    .map((trace) => renderTraceConversation(trace))
    .join("");
}

// 渲染逻辑：展示一次模型调用中的 system/user/assistant/error 消息。
function renderTraceConversation(trace) {
  const messages = trace.messages || [];
  const assistantContent = trace.response?.content || JSON.stringify(trace.response || {}, null, 2);
  const requestContent = trace.request && Object.keys(trace.request).length ? JSON.stringify(trace.request, null, 2) : "";
  const bubbles = [];
  for (const message of messages) {
    bubbles.push(renderTraceBubble(message.role || "user", message.content || "", trace));
  }
  if (requestContent && !messages.length) {
    bubbles.push(renderTraceBubble("user", requestContent, trace));
  }
  if (trace.error) {
    bubbles.push(renderTraceBubble("error", trace.error, trace));
  } else if (assistantContent && assistantContent !== "{}") {
    bubbles.push(renderTraceBubble("assistant", assistantContent, trace));
  }
  return `
    <article class="trace-conversation">
      <div class="trace-conversation-meta">
        <strong>${escapeHtml(traceTypeLabel(trace.type || "llm_call"))}</strong>
        <span>${escapeHtml(trace.model || "-")}</span>
        <span>${escapeHtml(formatTime(trace.created_at))}</span>
        <span>${escapeHtml(formatDuration(trace.latency_ms))}</span>
        <span class="badge ${escapeHtml(trace.status || "ok")}">${escapeHtml(trace.status || "ok")}</span>
      </div>
      ${bubbles.join("")}
    </article>
  `;
}

// 渲染逻辑：生成单条 system/user/assistant/error 气泡。
function renderTraceBubble(role, content, trace) {
  const normalized = role === "assistant" ? "assistant" : "input";
  const label = role === "assistant" ? "LLM" : role === "system" ? "SYS" : role === "error" ? "ERR" : "USER";
  const stage = traceStageLabel(trace, role);
  const title =
    role === "assistant"
      ? t("llmReply")
      : role === "system"
        ? t("systemInput")
        : role === "error"
          ? t("errorInfo")
          : t("userInput");
  const open = role === "assistant" || String(content).length <= 800 ? "open" : "";
  const meta =
    role === "assistant"
      ? `<div class="bubble-proof">trace_id: ${escapeHtml(trace.trace_id || "-")} · tools: ${escapeHtml(
          (trace.tools || []).join(", ") || "-",
        )}</div>`
      : "";
  return `
    <div class="trace-bubble-row ${normalized}">
      ${role === "assistant" ? `<div class="trace-avatar">${label}</div>` : ""}
      <details class="trace-bubble ${normalized} ${escapeHtml(role)}" ${open}>
        <summary>
          <span class="bubble-title">
            <span class="bubble-stage" title="${escapeHtml(stage.tooltip)}">${escapeHtml(stage.label)}</span>
            <span>${escapeHtml(title)}</span>
          </span>
          <span class="bubble-toggle">${escapeHtml(t("expandCollapse"))}</span>
        </summary>
        <pre>${escapeHtml(content)}</pre>
        ${meta}
      </details>
      ${role !== "assistant" ? `<div class="trace-avatar ${role === "error" ? "error" : "dark"}">${label}</div>` : ""}
    </div>
  `;
}

// 函数注释：根据 trace 类型和消息角色推断它属于哪个工作流环节。
function traceStageLabel(trace, role) {
  const type = trace.type || "llm_call";
  const roleLabels = {
    system: t("prompt"),
    user: t("input"),
    assistant: t("reply"),
    error: t("error"),
  };
  const stages = {
    chat_answer: { label: t("stageChatAnswer"), tech: "agent.answer_generator" },
    code_map_classification: { label: t("stageCodeMapClassification"), tech: "analysis.build_code_map.llm_classification" },
    project_logic_understanding: { label: t("stageProjectLogic"), tech: "analysis.understand_project_logic" },
    config_validation: { label: t("stageConfigValidation"), tech: "config.validate_llm" },
    embedding_validation: { label: t("stageEmbeddingValidation"), tech: "config.validate_embedding" },
    embedding: { label: t("stageEmbedding"), tech: "rag.embedding" },
  };
  const stage = stages[type] || { label: t("stageModelCall"), tech: type };
  const roleLabel = roleLabels[role] || t("request");
  return {
    label: `${stage.label} / ${roleLabel}`,
    tooltip: `${t("workflowStep")}：${stage.label}\n${t("technicalStage")}：${stage.tech}\n${t("traceType")}：${type}\n${t("messageRole")}：${role}\n${t("repo")}：${trace.repo_id || "-"}\n${t("task")}：${trace.task_type || "-"}\n${t("tools")}：${(trace.tools || []).join(", ") || "-"}`,
  };
}

// 函数注释：把 trace 类型转成简短中文标题。
function traceTypeLabel(type) {
  const labels = {
    chat_answer: t("stageChatAnswer"),
    code_map_classification: t("stageCodeMapClassification"),
    project_logic_understanding: t("stageProjectLogic"),
    config_validation: t("stageConfigValidation"),
    embedding_validation: t("stageEmbeddingValidation"),
    embedding: t("stageEmbedding"),
  };
  return labels[type] || t("stageModelCall");
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadStructure() {
  if (!state.repoId) {
    els.structureOutput.innerHTML = `<div class="empty">${escapeHtml(t("selectOrAnalyzeFirst"))}</div>`;
    return;
  }
  els.loadStructureBtn.disabled = true;
  els.structureOutput.innerHTML = `<div class="empty">${escapeHtml(t("buildingStructure"))}</div>`;
  try {
    state.structure = await window.api.structure(state.repoId);
    renderStructure();
  } catch (error) {
    els.structureOutput.innerHTML = `<div class="empty">${escapeHtml(t("structureFailed", { message: error.message }))}</div>`;
  } finally {
    els.loadStructureBtn.disabled = false;
  }
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function setStructureView(view) {
  state.structureView = view;
  for (const button of els.structureViewButtons) {
    button.classList.toggle("active", button.dataset.structureView === view);
  }
  renderStructure();
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderStructure() {
  if (!state.structure) {
    return;
  }
  if (state.structureView === "graph") {
    renderModuleGraph();
  } else {
    renderDirectoryTree();
  }
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderDirectoryTree() {
  const corePaths = new Set((state.structure.core_directories || []).map((item) => item.path));
  els.structureOutput.innerHTML = renderTreeNode(state.structure.tree, corePaths);
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderTreeNode(node, corePaths) {
  const path = node.path || ".";
  const isCore = corePaths.has(path);
  const children = node.children || [];
  const label = escapeHtml(node.name || ".");
  const escapedPath = escapeHtml(path);
  if (node.type === "directory") {
    const childHtml = children.map((child) => renderTreeNode(child, corePaths)).join("");
    return `
      <div class="tree-node ${isCore ? "tree-core" : ""}">
        <details ${path === "." ? "open" : ""}>
          <summary data-tree-path="${escapedPath}" data-tree-type="directory">
            <span>📁</span><span>${label}</span><span class="node-kind">${escapedPath}</span>
          </summary>
          ${childHtml}
        </details>
      </div>
    `;
  }
  const module = moduleFromStructurePath(path);
  return `
    <div class="tree-node">
      <div class="tree-file ${isCore ? "tree-core" : ""}" data-tree-path="${escapedPath}" data-tree-type="file">
        <span>📄</span><span>${label}</span><span class="badge">${escapeHtml(module)}</span>
      </div>
    </div>
  `;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function inferModuleFromPath(path) {
  const parts = path.toLowerCase().split("/");
  const fileName = parts[parts.length - 1] || "";
  if (path === "app/main.py") return "Entry";
  if (fileName.startsWith("test_") || parts.some((part) => part === "tests" || part === "test" || part === "testing" || part.endsWith("_testing"))) {
    return "Test";
  }
  if (parts.some((part) => ["docs", "doc", "documentation", "docs_src", "examples", "example", "tutorial", "tutorials"].includes(part))) {
    return "Example";
  }
  if (parts.some((part) => ["api", "apis", "route", "routes", "router", "routers", "endpoint", "endpoints", "controller", "controllers", "views"].includes(part))) {
    return "API";
  }
  if (parts.includes("services")) return "Service";
  if (parts.includes("agent")) return "Agent";
  if (parts.includes("tools")) return "Tool";
  if (parts.includes("schemas")) return "Schema";
  if (parts.includes("storage")) return "Storage";
  if (parts.includes("core")) return "Core";
  if (parts.includes("mcp")) return "MCP";
  if (parts.includes("static")) return "Static";
  if (parts.includes("tests")) return "Test";
  return "Other";
}

// 函数注释：优先使用后端结构模块结果，找不到时再用前端路径规则兜底。
function moduleFromStructurePath(path) {
  if (state.structure?.modules) {
    for (const module of state.structure.modules) {
      if ((module.files || []).some((file) => file.path === path)) {
        return module.name;
      }
    }
  }
  return inferModuleFromPath(path);
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderModuleGraph() {
  const rows = [
    ["Entry"],
    ["API", "Static"],
    ["Service", "Agent", "Tool"],
    ["Schema", "Storage", "Core", "MCP"],
    ["Example", "Test", "Other"],
  ];
  const modulesByName = new Map(state.structure.modules.map((item) => [item.name, item]));
  const rowHtml = rows
    .map((row) => {
      const nodes = row
        .filter((name) => modulesByName.has(name))
        .map((name) => renderModuleNode(modulesByName.get(name)))
        .join("");
      return nodes ? `<div class="module-row">${nodes}</div>` : "";
    })
    .join("");
  const edges = (state.structure.edges || [])
    .map(
      (edge) =>
        `<div class="edge-item"><strong>${escapeHtml(edge.source)}</strong> → <strong>${escapeHtml(
          edge.target,
        )}</strong>: ${escapeHtml(edge.reason)}</div>`,
    )
    .join("");
  els.structureOutput.innerHTML = `<div class="module-graph">${rowHtml}<div class="edge-list">${edges}</div></div>`;
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderModuleNode(module) {
  return `
    <button class="module-node" type="button" data-module-name="${escapeHtml(module.name)}">
      <div class="module-title">
        <span>${escapeHtml(module.name)}</span>
        <span class="badge">${escapeHtml(t("filesUnit", { count: module.file_count }))}</span>
      </div>
      <div class="module-desc">${escapeHtml(module.description)}</div>
      <div class="module-stats">${escapeHtml(t("classesUnit", { count: module.class_count }))} · ${escapeHtml(
        t("functionsUnit", { count: module.function_count }),
      )}</div>
    </button>
  `;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function inspectStructureTarget(target) {
  const path = target.dataset.treePath;
  const type = target.dataset.treeType;
  if (!path) {
    return;
  }
  const module = moduleFromStructurePath(path);
  els.structureInspector.innerHTML = `
    <h3>${escapeHtml(type === "directory" ? t("directory") : t("file"))}</h3>
    <p><strong>${escapeHtml(t("path"))}</strong><br>${escapeHtml(path)}</p>
    <p><strong>Module</strong><br>${escapeHtml(module)}</p>
    <p><strong>${escapeHtml(t("usage"))}</strong><br>${escapeHtml(describeModule(module))}</p>
  `;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function inspectModule(moduleName) {
  const module = state.structure.modules.find((item) => item.name === moduleName);
  if (!module) {
    return;
  }
  els.structureInspector.innerHTML = `
    <h3>${escapeHtml(module.name)}</h3>
    <p>${escapeHtml(module.description)}</p>
    <p><strong>${escapeHtml(t("files"))}</strong>: ${module.file_count}<br><strong>${escapeHtml(t("classes"))}</strong>: ${
      module.class_count
    }<br><strong>${escapeHtml(t("functions"))}</strong>: ${module.function_count}</p>
    <p><strong>${escapeHtml(t("representativeFiles"))}</strong></p>
    <ul>${module.files
      .slice(0, 8)
      .map((file) => `<li>${escapeHtml(file.path)}</li>`)
      .join("")}</ul>
  `;
  if (state.codeMap) {
    els.moduleFilter.value = module.name;
    renderCodeMap();
  }
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function describeModule(module) {
  const descriptions = {
    Entry: "Application boot and route/static registration.",
    API: "HTTP routes and request handling.",
    Frontend: "Browser screens, components, hooks, and client-side state.",
    Service: "Core repository analysis logic.",
    Agent: "Question planning, tool routing, and answer generation.",
    Tool: "Adapters for Agent and MCP calls.",
    Schema: "Request and response data contracts.",
    Storage: "Database models and sessions.",
    Core: "Settings, logging, and exceptions.",
    MCP: "MCP tool server integration.",
    Static: "Browser demo assets.",
    Example: "Documentation, tutorial, sample, or generated demonstration code.",
    Test: "Regression coverage.",
  };
  const enDescriptions = descriptions;
  const zhDescriptions = {
    Entry: "应用启动、路由注册和静态资源挂载。",
    API: "HTTP 路由和请求处理。",
    Frontend: "浏览器页面、组件、hooks 和客户端状态。",
    Service: "核心仓库分析逻辑。",
    Agent: "问题规划、工具路由和答案生成。",
    Tool: "Agent 与 MCP 调用适配器。",
    Schema: "请求和响应数据契约。",
    Storage: "数据库模型和会话。",
    Core: "配置、日志和异常。",
    MCP: "MCP 工具服务集成。",
    Static: "浏览器演示资源。",
    Example: "文档、教程、示例或生成演示代码。",
    Test: "回归测试覆盖。",
  };
  return (state.lang === "zh-CN" ? zhDescriptions[module] : enDescriptions[module]) || t("supportingModule");
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadCodeMap() {
  if (!state.repoId) {
    els.codeMapOutput.innerHTML = `<div class="empty">${escapeHtml(t("selectOrAnalyzeFirst"))}</div>`;
    return;
  }
  els.loadCodeMapBtn.disabled = true;
  els.codeMapOutput.innerHTML = `<div class="empty">${escapeHtml(t("buildingCodeMap"))}</div>`;
  try {
    state.codeMap = await window.api.codeMap(state.repoId);
    renderCodeMapFilters();
    renderCodeMap();
  } catch (error) {
    els.codeMapOutput.innerHTML = `<div class="empty">${escapeHtml(t("codeMapFailed", { message: error.message }))}</div>`;
  } finally {
    els.loadCodeMapBtn.disabled = false;
  }
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderCodeMapFilters() {
  const modules = Object.keys(state.codeMap.summary.modules || {}).sort();
  const current = els.moduleFilter.value;
  els.moduleFilter.innerHTML = `<option value="">${escapeHtml(t("allModules"))}</option>`;
  for (const module of modules) {
    const option = document.createElement("option");
    option.value = module;
    option.textContent = `${module} (${state.codeMap.summary.modules[module]})`;
    els.moduleFilter.append(option);
  }
  els.moduleFilter.value = modules.includes(current) ? current : "";
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderCodeMap() {
  if (!state.codeMap) {
    return;
  }
  const summary = state.codeMap.summary;
  els.codeMapMetrics.innerHTML =
    metric(t("files"), summary.total_files) +
    metric(t("classes"), summary.total_classes) +
    metric(t("functions"), summary.total_functions) +
    metric(t("mode"), summary.mode);

  const query = els.codeSearchInput.value.trim().toLowerCase();
  const moduleFilter = els.moduleFilter.value;
  const files = state.codeMap.files
    .filter((file) => !moduleFilter || file.module === moduleFilter)
    .filter((file) => matchesQuery(file, query))
    .slice(0, 80);

  if (!files.length) {
    els.codeMapOutput.innerHTML = `<div class="empty">${escapeHtml(t("noFilesMatched"))}</div>`;
    return;
  }
  els.codeMapMetrics.innerHTML += metric(t("visibleFiles"), files.length);
  els.codeMapOutput.innerHTML = `
    ${renderModuleOverview(state.codeMap.summary.modules || {}, moduleFilter)}
    <div class="file-list">${files.map((file, index) => renderFileCard(file, index)).join("")}</div>
  `;
}

// 渲染逻辑：展示模块分布，并允许用户快速切换模块筛选。
function renderModuleOverview(modules, activeModule) {
  const entries = Object.entries(modules).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  if (!entries.length) {
    return "";
  }
  return `
    <section class="module-overview">
      <h3>${escapeHtml(t("moduleOverview"))}</h3>
      <div class="module-chip-grid">
        ${entries
          .map(([module, count]) => {
            const activeClass = module === activeModule ? " active" : "";
            return `
              <button class="module-chip${activeClass}" type="button" data-code-map-module="${escapeHtml(module)}">
                <strong>${escapeHtml(module)}</strong>
                <span>${escapeHtml(t("filesUnit", { count }))}</span>
                <small>${escapeHtml(describeModule(module))}</small>
              </button>
            `;
          })
          .join("")}
      </div>
    </section>
  `;
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function matchesQuery(file, query) {
  if (!query) {
    return true;
  }
  const haystack = [
    file.path,
    file.module,
    file.role,
    file.value,
    ...file.classes.map((item) => item.name),
    ...file.classes.flatMap((item) => item.methods.map((method) => method.name)),
    ...file.functions.map((item) => item.name),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(query);
}

// 函数注释：从符号和导入中提炼文件用途，优先回答“这个文件做什么”。
function buildFileOverview(file) {
  const entries = collectEntryNames(file);
  const dependencies = collectServiceDependencies(file);
  const entryText = entries.length ? entries.slice(0, 4).join("、") : t("noKeyEntries");
  const dependencyText = dependencies.length ? dependencies.join("、") : t("noDependencies");
  return {
    purpose: inferFilePurpose(file, entries, dependencies),
    timing: inferReadTiming(file),
    entries: entryText,
    dependencies: dependencyText,
  };
}

// 函数注释：收集最值得看的函数或方法入口。
function collectEntryNames(file) {
  const methods = file.classes.flatMap((item) => item.methods || []);
  return [...file.functions, ...methods]
    .map((item) => item.name)
    .filter((name) => name && !name.startsWith("__") && name !== "constructor")
    .slice(0, 8);
}

// 函数注释：从导入中识别服务层依赖。
function collectServiceDependencies(file) {
  return (file.imports || [])
    .filter((item) => item.startsWith("app.services."))
    .map((item) => item.split(".").pop())
    .filter(Boolean)
    .map((name) => toPascalName(name))
    .slice(0, 4);
}

// 函数注释：根据模块、类名、入口方法和依赖生成更具体的文件用途。
function inferFilePurpose(file, entries, dependencies) {
  const primaryClass = file.classes[0]?.name || "";
  const entryText = entries.length ? `，主要入口是 ${entries.slice(0, 3).join("、")}` : "";
  const dependencyText = dependencies.length ? dependencies.join("、") : "内部服务";
  if (file.module === "Tool") {
    return `把 ${dependencyText} 的能力封装成 Agent/MCP 可调用工具${entryText}。`;
  }
  if (file.module === "API") {
    return `定义 HTTP 接口，把外部请求转换成服务层调用${entryText}。`;
  }
  if (file.module === "Service") {
    return `承载核心业务逻辑，围绕 ${primaryClass || file.name} 组织仓库分析能力${entryText}。`;
  }
  if (file.module === "Agent") {
    return `组织智能体流程，负责问题判断、工具调度或答案生成${entryText}。`;
  }
  if (file.module === "Schema") {
    return `定义请求/响应数据结构，让 API、前端和服务层按同一份契约传递数据。`;
  }
  if (file.module === "Frontend" || file.module === "Static") {
    return `实现浏览器界面交互，把仓库分析结果展示给用户并处理页面操作${entryText}。`;
  }
  if (file.module === "Storage") {
    return `定义数据存储结构或数据库会话，支撑仓库记录、报告和历史数据持久化。`;
  }
  if (file.module === "Test") {
    return `验证关键行为是否符合预期，保护后续修改不破坏现有功能${entryText}。`;
  }
  return file.value || file.role || describeModule(file.module);
}

// 函数注释：告诉读者什么时候应该打开这个文件。
function inferReadTiming(file) {
  const timings = {
    Entry: "想了解应用启动、路由挂载和静态资源服务时先看这里。",
    API: "想知道某个功能从哪个 HTTP 入口进入系统时看这里。",
    Service: "想追核心实现、业务规则或数据加工流程时看这里。",
    Tool: "想知道 Agent/MCP 能调用哪些内部能力，以及调用参数如何传递时看这里。",
    Agent: "想理解问答流程、工具选择或智能体状态流转时看这里。",
    Schema: "想确认请求、响应或内部数据结构字段时看这里。",
    Frontend: "想调整页面展示、交互或前端状态时看这里。",
    Static: "想调整页面展示、交互或前端状态时看这里。",
    Storage: "想理解数据表、会话和持久化边界时看这里。",
    Test: "想确认预期行为或补回归用例时看这里。",
  };
  return timings[file.module] || "想理解这个模块的辅助职责和关联符号时看这里。";
}

// 函数注释：把 snake_case 服务名展示成更接近类名的形式。
function toPascalName(value) {
  return value
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join("");
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderFileCard(file, index) {
  const classHtml = file.classes.length
    ? file.classes.slice(0, 12).map(renderClassBlock).join("")
    : `<div class="symbol-role">${escapeHtml(t("noClasses"))}</div>`;
  const functionHtml = file.functions.length
    ? `<div class="symbol-list">${file.functions.slice(0, 16).map((item) => renderSymbol(item, "function")).join("")}</div>`
    : `<div class="symbol-role">${escapeHtml(t("noFunctions"))}</div>`;
  const confidenceValue = Number(file.classification_confidence || 0);
  const confidence = confidenceValue > 0 ? ` ${confidenceValue.toFixed(2)}` : "";
  const source = file.classification_source || "rule";
  const methodCount = file.classes.reduce((total, item) => total + item.methods.length, 0);
  const symbolCount = file.classes.length + methodCount + file.functions.length;
  const overview = buildFileOverview(file);
  const imports = file.imports && file.imports.length
    ? file.imports.slice(0, 12).map((item) => `<span>${escapeHtml(item)}</span>`).join("")
    : `<span>${escapeHtml(t("noImports"))}</span>`;
  return `
    <details class="file-card" ${index < 3 ? "open" : ""}>
      <summary>
        <div class="file-head">
          <div>
            <div class="file-path">${escapeHtml(file.path)}</div>
            <div class="file-purpose">${escapeHtml(overview.purpose)}</div>
          </div>
          <div class="badge-stack">
            <span class="badge">${escapeHtml(file.module)}</span>
            <span class="badge subtle">${escapeHtml(source)}${escapeHtml(confidence)}</span>
          </div>
        </div>
        <div class="file-meta">${escapeHtml(
          t("lineCount", { lines: file.line_count, classes: file.classes.length, functions: file.functions.length }),
        )} · ${escapeHtml(t("functionsUnit", { count: symbolCount }))}</div>
      </summary>
      <div class="file-body">
        <div class="file-brief-grid">
          ${renderBriefItem(t("whatItDoes"), overview.purpose)}
          ${renderBriefItem(t("whenToRead"), overview.timing)}
          ${renderBriefItem(t("keyEntries"), overview.entries)}
          ${renderBriefItem(t("dependsOn"), overview.dependencies)}
        </div>
        <div class="classification-panel">
          <strong>${escapeHtml(t("classifierEvidence"))}</strong>
          <p>${escapeHtml(file.classification_reason || describeModule(file.module))}</p>
        </div>
        <div class="import-strip">
          <strong>${escapeHtml(t("imports"))}</strong>
          <div>${imports}</div>
        </div>
        <div class="symbol-section-grid">
          <section>
            <h4>${escapeHtml(t("classesAndMethods"))}</h4>
            ${classHtml}
          </section>
          <section>
            <h4>${escapeHtml(t("topLevelFunctions"))}</h4>
            ${functionHtml}
          </section>
        </div>
      </div>
    </details>
  `;
}

// 渲染逻辑：展示文件概览中的单个信息块。
function renderBriefItem(label, value) {
  return `
    <div class="brief-item">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(value)}</strong>
    </div>
  `;
}

// 渲染逻辑：按类分组展示方法，避免方法和顶层函数混在一起。
function renderClassBlock(item) {
  const methods = item.methods && item.methods.length
    ? item.methods.slice(0, 10).map((method) => renderSymbol(method, "method")).join("")
    : `<div class="symbol-role">${escapeHtml(t("methodCount", { count: 0 }))}</div>`;
  return `
    <div class="class-block">
      ${renderSymbol(item, "class")}
      <div class="method-list">${methods}</div>
    </div>
  `;
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderSymbol(symbol, kind) {
  const args = symbol.args && symbol.args.length ? `(${symbol.args.join(", ")})` : "";
  return `
    <div class="symbol">
      <div class="symbol-name">${escapeHtml(symbolKindLabel(kind))} · ${escapeHtml(symbol.name)}${escapeHtml(args)}</div>
      <div class="symbol-role">${escapeHtml(t("line", { line: symbol.line }))}: ${escapeHtml(symbol.role || t("noRole"))}</div>
    </div>
  `;
}

// 函数注释：把符号类型本地化展示。
function symbolKindLabel(kind) {
  if (kind === "class") return t("classKind");
  if (kind === "method") return t("methodKind");
  return t("functionKind");
}

// 加载逻辑：读取项目运行逻辑档案，并渲染文件阅读记录和调用脉络。
async function loadProjectLogic() {
  if (!state.repoId) {
    els.projectLogicOutput.innerHTML = `<div class="empty">${escapeHtml(t("selectOrAnalyzeFirst"))}</div>`;
    return;
  }
  els.loadProjectLogicBtn.disabled = true;
  els.projectLogicOutput.innerHTML = `<div class="empty">${escapeHtml(t("understandingProjectLogic"))}</div>`;
  try {
    state.projectLogic = await window.api.projectLogic(state.repoId);
    renderProjectLogic();
    await loadLlmTraces();
  } catch (error) {
    els.projectLogicOutput.innerHTML = `<div class="empty">${escapeHtml(t("projectLogicFailed", { message: error.message }))}</div>`;
  } finally {
    els.loadProjectLogicBtn.disabled = false;
  }
}

// 渲染逻辑：展示项目整体脉络、运行步骤、文件档案和关系边。
function renderProjectLogic() {
  const logic = state.projectLogic;
  const steps = logic.runtime_steps || [];
  const notes = logic.file_notes || [];
  const edges = logic.edges || [];
  els.projectLogicOutput.innerHTML = `
    <section class="logic-overview">
      <div class="logic-source">${escapeHtml(t("understandingSource"))}: ${escapeHtml(logic.source || "rule")}</div>
      <p>${escapeHtml(logic.overview || t("noOverview"))}</p>
    </section>
    <section>
      <h3>${escapeHtml(t("runtimeFlow"))}</h3>
      <div class="logic-steps">
        ${steps
          .map(
            (step, index) => `
              <div class="logic-step">
                <span>${index + 1}</span>
                <div>
                  <strong>${escapeHtml(step.step || `Step ${index + 1}`)}</strong>
                  <p>${escapeHtml(step.description || "")}</p>
                  ${
                    step.evidence
                      ? `<small>${escapeHtml(t("evidence"))}: ${escapeHtml((step.evidence || []).join(", "))}</small>`
                      : ""
                  }
                </div>
              </div>
            `,
          )
          .join("")}
      </div>
    </section>
    <section>
      <h3>${escapeHtml(t("readingArchive"))}</h3>
      <div class="logic-file-grid">
        ${notes.slice(0, 40).map(renderLogicFileNote).join("")}
      </div>
    </section>
    <section>
      <h3>${escapeHtml(t("relationClues"))}</h3>
      <div class="edge-list">
        ${
          edges.length
            ? edges
                .map(
                  (edge) =>
                    `<div class="edge-item"><strong>${escapeHtml(edge.source)}</strong> -> <strong>${escapeHtml(
                      edge.target,
                    )}</strong>: ${escapeHtml(edge.reason || "")}</div>`,
                )
                .join("")
            : `<div class="empty">${escapeHtml(t("noRelationEdges"))}</div>`
        }
      </div>
    </section>
  `;
}

// 渲染逻辑：展示单个文件在项目运行逻辑里的作用。
function renderLogicFileNote(note) {
  return `
    <details class="logic-file-card">
      <summary>
        <div>
          <strong>${escapeHtml(note.path)}</strong>
          <div class="file-meta">${escapeHtml(note.module)} · ${escapeHtml(note.source || "rule")} · ${escapeHtml(t("confidence"))} ${escapeHtml(
            String(note.confidence ?? "-"),
          )}</div>
        </div>
      </summary>
      <p>${escapeHtml(note.llm_summary || note.rule_summary || "")}</p>
      <p><strong>${escapeHtml(t("runtimeRole"))}</strong><br>${escapeHtml(note.runtime_role || "")}</p>
      ${renderLogicSymbolDetails(note)}
      ${renderLogicEvidence(note.key_evidence || [])}
    </details>
  `;
}

// 渲染逻辑：展示文件中的关键类、函数和方法职责。
function renderLogicSymbolDetails(note) {
  const details = note.symbol_details || (note.symbols || []).map((name) => ({ name, kind: "function", line: 0, role: "" }));
  if (!details.length) {
    return `
      <section class="logic-symbol-section">
        <h4>${escapeHtml(t("keyMethods"))}</h4>
        <div class="symbol-role">${escapeHtml(t("noMethodDetails"))}</div>
      </section>
    `;
  }
  return `
    <section class="logic-symbol-section">
      <h4>${escapeHtml(t("keyMethods"))}</h4>
      <div class="logic-symbol-list">
        ${details.slice(0, 14).map(renderLogicSymbol).join("")}
      </div>
    </section>
  `;
}

// 渲染逻辑：展示单个关键方法。
function renderLogicSymbol(item) {
  const line = Number(item.line || 0);
  return `
    <div class="logic-symbol-item">
      <div>
        <strong>${escapeHtml(symbolKindLabel(item.kind || "function"))} · ${escapeHtml(item.name || "")}</strong>
        <small>${line > 0 ? escapeHtml(t("line", { line })) : ""}</small>
      </div>
      <p>${escapeHtml(item.role || t("noRole"))}</p>
    </div>
  `;
}

// 渲染逻辑：将证据片段作为辅助信息折叠展示。
function renderLogicEvidence(evidence) {
  if (!evidence.length) {
    return "";
  }
  return `
    <details class="logic-evidence">
      <summary>${escapeHtml(t("evidence"))}</summary>
      <pre>${escapeHtml(JSON.stringify(evidence.slice(0, 8), null, 2))}</pre>
    </details>
  `;
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function askQuestion() {
  if (!state.repoId) {
    setOutput(els.answerOutput, t("selectOrAnalyzeFirst"));
    return;
  }
  const question = els.questionInput.value.trim();
  if (!question) {
    setOutput(els.answerOutput, t("enterQuestionFirst"));
    return;
  }
  els.askBtn.disabled = true;
  setOutput(els.answerOutput, t("asking"));
  els.chatWorkflowOutput.innerHTML = `<div class="empty">${escapeHtml(t("runningAgentWorkflow"))}</div>`;
  try {
    const result = await window.api.chat({ repo_id: state.repoId, question });
    setOutput(
      els.answerOutput,
      `${result.answer}\n\n${t("taskType")}: ${result.task_type || "-"}\n${t("tools")}: ${result.tools.join(
        ", ",
      )}\nLLM Trace: ${(result.llm_trace_ids || []).join(", ") || t("none")}\n\n${t("references")}:\n${JSON.stringify(
        result.references,
        null,
        2,
      )}`,
    );
    renderChatWorkflow(result);
    await loadLlmTraces();
  } catch (error) {
    setOutput(els.answerOutput, t("chatFailed", { message: error.message }));
    els.chatWorkflowOutput.innerHTML = `<div class="empty">${escapeHtml(
      t("workflowFailedBeforeDebug", { message: error.message }),
    )}</div>`;
  } finally {
    els.askBtn.disabled = false;
  }
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function generateReport() {
  if (!state.repoId) {
    setOutput(els.reportOutput, t("selectOrAnalyzeFirst"));
    return;
  }
  els.reportBtn.disabled = true;
  setOutput(els.reportOutput, t("generatingReport"));
  try {
    const result = await window.api.report({ repo_id: state.repoId });
    setOutput(
      els.reportOutput,
      `${t("path")}: ${result.report_path}\n\n${result.content.slice(0, 7000)}`,
    );
  } catch (error) {
    setOutput(els.reportOutput, t("reportFailed", { message: error.message }));
  } finally {
    els.reportBtn.disabled = false;
  }
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function loadConfig() {
  try {
    const config = await window.api.config();
    renderConfigStatus(config);
    els.llmApiKeyInput.value = "";
    els.llmApiKeyInput.placeholder = config.llm_api_key_set
      ? `Configured (${config.llm_api_key_preview})`
      : t("notConfigured");
    els.llmBaseUrlInput.value = config.llm_base_url;
    els.llmModelInput.value = config.llm_model;
    els.embeddingApiKeyInput.value = "";
    els.embeddingApiKeyInput.placeholder = config.embedding_api_key_set
      ? `Configured (${config.embedding_api_key_preview})`
      : t("notConfigured");
    els.embeddingBaseUrlInput.value = config.embedding_base_url;
    els.embeddingModelInput.value = config.embedding_model;
    els.repoBaseDirInput.value = config.repo_base_dir;
    els.vectorBaseDirInput.value = config.vector_base_dir;
    els.reportBaseDirInput.value = config.report_base_dir;
    els.artifactBaseDirInput.value = config.artifact_base_dir;
    els.databaseUrlInput.value = config.database_url;
    els.maxFileSizeInput.value = config.max_file_size_bytes;
    setOutput(els.configOutput, config);
    await loadWorkflowConfig();
  } catch (error) {
    setOutput(els.configOutput, t("configLoadFailed", { message: error.message }));
  }
}

// 加载逻辑：读取可编辑的智能体提示词、温度、禁用工具和任务路由。
async function loadWorkflowConfig() {
  const config = await window.api.workflowConfig();
  els.workflowPromptInput.value = config.system_prompt || "";
  els.workflowTemperatureInput.value = config.temperature ?? 0.2;
  els.workflowDisabledToolsInput.value = (config.disabled_tools || []).join(", ");
  els.workflowRoutesInput.value = JSON.stringify(config.task_routes || {}, null, 2);
  return config;
}

// 渲染逻辑：将结构化数据转换为用户可读的 HTML。
function renderConfigStatus(config) {
  els.configStatusGrid.innerHTML =
    statusCard(
      t("chatModel"),
      config.llm_api_key_set,
      config.llm_api_key_set
        ? `${t("configured")} ${config.llm_api_key_preview} · ${config.llm_model}`
        : t("chatNotConfiguredDetail"),
    ) +
    statusCard(
      t("embeddingModel"),
      config.embedding_api_key_set,
      config.embedding_api_key_set
        ? `${t("configured")} ${config.embedding_api_key_preview} · ${config.embedding_model}`
        : t("embeddingNotConfiguredDetail"),
    );
}

// 函数注释：完成与函数名称对应的页面状态、渲染或 API 交互逻辑。
function configPayload(includeSecrets) {
  const payload = {
    llm_base_url: els.llmBaseUrlInput.value.trim(),
    llm_model: els.llmModelInput.value.trim(),
    embedding_base_url: els.embeddingBaseUrlInput.value.trim(),
    embedding_model: els.embeddingModelInput.value.trim(),
    repo_base_dir: els.repoBaseDirInput.value.trim(),
    vector_base_dir: els.vectorBaseDirInput.value.trim(),
    report_base_dir: els.reportBaseDirInput.value.trim(),
    artifact_base_dir: els.artifactBaseDirInput.value.trim(),
    database_url: els.databaseUrlInput.value.trim(),
    max_file_size_bytes: Number(els.maxFileSizeInput.value),
  };
  if (includeSecrets && els.llmApiKeyInput.value) {
    payload.llm_api_key = els.llmApiKeyInput.value;
  }
  if (includeSecrets && els.embeddingApiKeyInput.value) {
    payload.embedding_api_key = els.embeddingApiKeyInput.value;
  }
  return payload;
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function saveConfig() {
  els.saveConfigBtn.disabled = true;
  try {
    const result = await window.api.saveConfig(configPayload(true));
    setOutput(els.configOutput, result);
    await loadHealth();
    await loadConfig();
  } catch (error) {
    setOutput(els.configOutput, t("configSaveFailed", { message: error.message }));
  } finally {
    els.saveConfigBtn.disabled = false;
  }
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function validateConfig(useFormValues = true) {
  els.validateConfigBtn.disabled = true;
  const payload = useFormValues ? configPayload(true) : {};
  payload.validate_llm = true;
  payload.validate_embedding = true;
  try {
    const result = await window.api.validateConfig(payload);
    setOutput(els.configOutput, result);
    await loadLlmTraces();
    els.configStatusGrid.innerHTML =
      statusCard(t("chatValidation"), result.llm.status === "ok", `${result.llm.status}: ${result.llm.message}`) +
      statusCard(
        t("embeddingValidation"),
        result.embedding.status === "ok",
        `${result.embedding.status}: ${result.embedding.message}`,
      );
    return result;
  } catch (error) {
    setOutput(els.configOutput, t("configValidationFailed", { message: error.message }));
    return null;
  } finally {
    els.validateConfigBtn.disabled = false;
  }
}

// 加载逻辑：从后端 API 获取数据，并把结果同步到页面状态和视图。
async function saveAndValidateConfig() {
  els.saveValidateConfigBtn.disabled = true;
  try {
    await saveConfig();
    await validateConfig(false);
  } finally {
    els.saveValidateConfigBtn.disabled = false;
  }
}

// 加载逻辑：保存智能体提示词、温度、禁用工具和任务路由配置。
async function saveWorkflowConfig() {
  els.saveWorkflowConfigBtn.disabled = true;
  try {
    const routes = JSON.parse(els.workflowRoutesInput.value || "{}");
    const disabledTools = els.workflowDisabledToolsInput.value
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
    const payload = {
      system_prompt: els.workflowPromptInput.value,
      temperature: Number(els.workflowTemperatureInput.value || 0.2),
      disabled_tools: disabledTools,
      task_routes: routes,
    };
    const result = await window.api.saveWorkflowConfig(payload);
    setOutput(els.configOutput, result);
  } catch (error) {
    setOutput(els.configOutput, t("workflowConfigSaveFailed", { message: error.message }));
  } finally {
    els.saveWorkflowConfigBtn.disabled = false;
  }
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function applyProviderPreset(value) {
  const presets = {
    openai: { baseUrl: "https://api.openai.com/v1", model: "gpt-4o-mini" },
    deepseek: { baseUrl: "https://api.deepseek.com/v1", model: "deepseek-chat" },
    qwen: { baseUrl: "https://dashscope.aliyuncs.com/compatible-mode/v1", model: "qwen-plus" },
  };
  const preset = presets[value];
  if (!preset) return;
  els.llmBaseUrlInput.value = preset.baseUrl;
  els.llmModelInput.value = preset.model;
}

// 状态切换逻辑：更新内存状态和对应的页面激活样式。
function applyEmbeddingPreset(value) {
  const presets = {
    openai: { baseUrl: "https://api.openai.com/v1", model: "text-embedding-3-small" },
    qwen: { baseUrl: "https://dashscope.aliyuncs.com/compatible-mode/v1", model: "text-embedding-v3" },
  };
  const preset = presets[value];
  if (!preset) return;
  els.embeddingBaseUrlInput.value = preset.baseUrl;
  els.embeddingModelInput.value = preset.model;
}

// 事件处理：总览快捷入口直接切换到目标功能，并按需加载对应数据。
async function handleQuickAction(event) {
  const button = event.target.closest("[data-open-tab]");
  if (!button) {
    return;
  }
  const tab = button.dataset.openTab;
  const loadView = button.dataset.loadView;
  setTab(tab);
  if (loadView === "structure") await loadStructure();
  if (loadView === "codeMap") await loadCodeMap();
  if (loadView === "projectLogic") await loadProjectLogic();
  if (loadView === "report") await generateReport();
}

// 事件绑定：把页面控件连接到对应的交互处理函数。
els.modeButtons.forEach((button) => button.addEventListener("click", () => setMode(button.dataset.mode)));
els.langButtons.forEach((button) => button.addEventListener("click", () => setLanguage(button.dataset.lang)));
els.tabButtons.forEach((button) => button.addEventListener("click", () => setTab(button.dataset.tab)));
els.structureViewButtons.forEach((button) =>
  button.addEventListener("click", () => setStructureView(button.dataset.structureView)),
);
els.analyzeBtn.addEventListener("click", analyzeRepo);
els.loadStructureBtn.addEventListener("click", loadStructure);
els.loadCodeMapBtn.addEventListener("click", loadCodeMap);
els.loadProjectLogicBtn.addEventListener("click", loadProjectLogic);
els.askBtn.addEventListener("click", askQuestion);
els.reportBtn.addEventListener("click", generateReport);
els.refreshTracesBtn.addEventListener("click", loadLlmTraces);
els.refreshTraceChatBtn.addEventListener("click", loadLlmTraces);
els.artifactSummary.addEventListener("click", handleQuickAction);
els.validateConfigBtn.addEventListener("click", () => validateConfig(true));
els.saveConfigBtn.addEventListener("click", saveConfig);
els.saveValidateConfigBtn.addEventListener("click", saveAndValidateConfig);
els.reloadWorkflowConfigBtn.addEventListener("click", () =>
  loadWorkflowConfig()
    .then((config) => setOutput(els.configOutput, config))
    .catch((error) => setOutput(els.configOutput, t("workflowConfigLoadFailed", { message: error.message }))),
);
els.saveWorkflowConfigBtn.addEventListener("click", saveWorkflowConfig);
els.providerPresetSelect.addEventListener("change", (event) => applyProviderPreset(event.target.value));
els.embeddingPresetSelect.addEventListener("change", (event) => applyEmbeddingPreset(event.target.value));
els.refreshReposBtn.addEventListener("click", loadRepos);
els.repoSelect.addEventListener("change", (event) => selectRepo(event.target.value));
els.structureOutput.addEventListener("click", (event) => {
  const treeTarget = event.target.closest("[data-tree-path]");
  if (treeTarget) {
    inspectStructureTarget(treeTarget);
    return;
  }
  const moduleTarget = event.target.closest("[data-module-name]");
  if (moduleTarget) {
    inspectModule(moduleTarget.dataset.moduleName);
    setTab("codeMap");
  }
});
els.codeSearchInput.addEventListener("input", renderCodeMap);
els.moduleFilter.addEventListener("change", renderCodeMap);
els.codeMapOutput.addEventListener("click", (event) => {
  const chip = event.target.closest("[data-code-map-module]");
  if (!chip) return;
  els.moduleFilter.value = chip.dataset.codeMapModule || "";
  renderCodeMap();
});

setMode("local");
applyLanguage();
loadHealth();
loadConfig();
loadLlmTraces();
loadRepos().catch((error) => setOutput(els.analysisOutput, t("repoLoadFailed", { message: error.message })));
