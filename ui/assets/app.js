const STALE_SNAPSHOT_MINUTES = 360;
const LOG_ERROR_PATTERN = /(error|traceback|exception|failed|permission denied)/i;

const state = {
  data: null,
  refreshing: false,
  selectedArtifactPath: null,
  selectedExportPath: null,
  artifactFilter: "all",
  artifactQuery: "",
  artifactPreviews: new Map(),
  loadingArtifactPath: null,
  negotiationStateFilter: "all",
  negotiationQuery: "",
  logFilters: {
    hh: "all",
    launchd: "all",
  },
};

const dom = {
  particleCanvas: document.getElementById("particleCanvas"),
  heroStatus: document.getElementById("heroStatus"),
  refreshButton: document.getElementById("refreshButton"),
  searchChip: document.getElementById("searchChip"),
  snapshotUpdatedAt: document.getElementById("snapshotUpdatedAt"),
  healthHero: document.getElementById("healthHero"),
  healthMetrics: document.getElementById("healthMetrics"),
  metaRow: document.getElementById("metaRow"),
  alertSummary: document.getElementById("alertSummary"),
  alertList: document.getElementById("alertList"),
  taskGrid: document.getElementById("taskGrid"),
  jobSummaryGrid: document.getElementById("jobSummaryGrid"),
  jobMonitorTable: document.getElementById("jobMonitorTable"),
  jobHistoryTable: document.getElementById("jobHistoryTable"),
  pipelineMetrics: document.getElementById("pipelineMetrics"),
  historyChart: document.getElementById("historyChart"),
  historyStrip: document.getElementById("historyStrip"),
  stateBars: document.getElementById("stateBars"),
  negotiationSummary: document.getElementById("negotiationSummary"),
  negotiationControls: document.getElementById("negotiationControls"),
  negotiationsTable: document.getElementById("negotiationsTable"),
  errorSummary: document.getElementById("errorSummary"),
  errorList: document.getElementById("errorList"),
  downloadList: document.getElementById("downloadList"),
  hhLogPath: document.getElementById("hhLogPath"),
  hhLogBox: document.getElementById("hhLogBox"),
  launchdLogPath: document.getElementById("launchdLogPath"),
  launchdLogBox: document.getElementById("launchdLogBox"),
  exportStudio: document.getElementById("exportStudio"),
  exportStageTitle: document.getElementById("exportStageTitle"),
  exportStageDescription: document.getElementById("exportStageDescription"),
  exportToolbar: document.getElementById("exportToolbar"),
  exportNav: document.getElementById("exportNav"),
  exportStage: document.getElementById("exportStage"),
  artifactSummary: document.getElementById("artifactSummary"),
  artifactFilters: document.getElementById("artifactFilters"),
  artifactSearch: document.getElementById("artifactSearch"),
  artifactList: document.getElementById("artifactList"),
  artifactTitle: document.getElementById("artifactTitle"),
  artifactPath: document.getElementById("artifactPath"),
  artifactActions: document.getElementById("artifactActions"),
  artifactMeta: document.getElementById("artifactMeta"),
  artifactPreview: document.getElementById("artifactPreview"),
  employerBoard: document.getElementById("employerBoard"),
  skippedTable: document.getElementById("skippedTable"),
  contactsTable: document.getElementById("contactsTable"),
};

const particleState = {
  animationFrame: null,
  particles: [],
  width: 0,
  height: 0,
  context: null,
  reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)"),
};

const PRIMARY_EXPORTS = [
  {
    path: "index.html",
    label: "Dashboard HTML",
    title: "Dashboard HTML",
    description: "Экспортированный HTML dashboard внутри iframe.",
    mode: "dashboard",
  },
  {
    path: "hh_active_negotiations.csv",
    label: "Активные отклики CSV",
    title: "Активные отклики",
    description: "Табличный анализ активных откликов с фильтрацией по статусу и поиском.",
    mode: "negotiations_csv",
  },
  {
    path: "hh_active_negotiations.json",
    label: "Активные отклики JSON",
    title: "Negotiations JSON",
    description: "Структура данных и raw preview JSON.",
    mode: "negotiations_json",
  },
  {
    path: "hh_snapshot.json",
    label: "Snapshot JSON",
    title: "Snapshot JSON",
    description: "Сводка по экспорту: метрики, статусы, работодатели, контакты.",
    mode: "snapshot",
  },
  {
    path: "hh_state_counts.csv",
    label: "Статусы CSV",
    title: "State Counts",
    description: "Распределение откликов по статусам.",
    mode: "state_counts",
  },
  {
    path: "hh_employer_counts.csv",
    label: "Работодатели CSV",
    title: "Employer Counts",
    description: "Рейтинг работодателей по количеству активных откликов.",
    mode: "employers",
  },
  {
    path: "hh_resume_counts.csv",
    label: "Резюме CSV",
    title: "Resume Counts",
    description: "Распределение нагрузки между резюме.",
    mode: "resumes",
  },
  {
    path: "hh_skipped_by_reason.csv",
    label: "Причины пропусков CSV",
    title: "Skipped By Reason",
    description: "Причины пропусков по автоматической обработке.",
    mode: "skipped",
  },
  {
    path: "history/hh_export_runs.csv",
    label: "История запусков CSV",
    title: "История запусков",
    description: "Хронология экспортов и дельты между запусками.",
    mode: "history",
  },
];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function parseDate(value) {
  if (!value) return null;
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function formatDate(value) {
  const parsed = parseDate(value);
  if (!parsed) return value || "—";
  return parsed.toLocaleString("ru-RU", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function toNumber(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatNumber(value) {
  return toNumber(value).toLocaleString("ru-RU");
}

function formatPercent(value, total) {
  if (!total) return "0%";
  return `${((toNumber(value) / total) * 100).toFixed(1)}%`;
}

function formatDelta(value) {
  const numeric = toNumber(value);
  if (!numeric) return "0";
  return `${numeric > 0 ? "+" : ""}${numeric.toLocaleString("ru-RU")}`;
}

function sortByDateDesc(rows, fieldName) {
  return [...rows].sort((left, right) => {
    const leftValue = parseDate(left?.[fieldName])?.getTime() || 0;
    const rightValue = parseDate(right?.[fieldName])?.getTime() || 0;
    return rightValue - leftValue;
  });
}

function minutesBetween(date, now = new Date()) {
  if (!date) return null;
  return Math.max(0, Math.round((now.getTime() - date.getTime()) / 60000));
}

function formatAgeLabel(value) {
  const minutes = typeof value === "number" ? value : minutesBetween(parseDate(value));
  if (minutes == null) return "—";
  if (minutes < 1) return "только что";
  if (minutes < 60) return `${minutes} мин назад`;
  const hours = Math.floor(minutes / 60);
  const restMinutes = minutes % 60;
  if (hours < 24) return restMinutes ? `${hours} ч ${restMinutes} мин назад` : `${hours} ч назад`;
  const days = Math.floor(hours / 24);
  const restHours = hours % 24;
  return restHours ? `${days} д ${restHours} ч назад` : `${days} д назад`;
}

function metricCard(label, value, note = "") {
  return `
    <div class="metric-card">
      <div class="metric-label">${escapeHtml(label)}</div>
      <div class="metric-value">${escapeHtml(value)}</div>
      ${note ? `<div class="metric-note">${escapeHtml(note)}</div>` : ""}
    </div>
  `;
}

function randomBetween(min, max) {
  return min + Math.random() * (max - min);
}

function makeParticle(width, height) {
  return {
    x: Math.random() * width,
    y: Math.random() * height,
    vx: randomBetween(-0.06, 0.06),
    vy: randomBetween(-0.04, 0.04),
    radius: randomBetween(1.2, 3.2),
    alpha: randomBetween(0.06, 0.16),
  };
}

function resizeParticleCanvas() {
  const canvas = dom.particleCanvas;
  if (!canvas) return;

  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  const width = window.innerWidth;
  const height = window.innerHeight;
  canvas.width = Math.floor(width * ratio);
  canvas.height = Math.floor(height * ratio);
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;

  const context = canvas.getContext("2d");
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  particleState.context = context;
  particleState.width = width;
  particleState.height = height;
  const targetCount = Math.max(18, Math.min(44, Math.round((width * height) / 54000)));
  particleState.particles = Array.from({ length: targetCount }, () => makeParticle(width, height));
}

function drawParticleFrame() {
  const { context, width, height, particles, reducedMotion } = particleState;
  if (!context || !width || !height) return;

  context.clearRect(0, 0, width, height);
  for (const particle of particles) {
    if (!reducedMotion.matches) {
      particle.x += particle.vx;
      particle.y += particle.vy;
    }
    if (particle.x < -16) particle.x = width + 16;
    if (particle.x > width + 16) particle.x = -16;
    if (particle.y < -16) particle.y = height + 16;
    if (particle.y > height + 16) particle.y = -16;

    const gradient = context.createRadialGradient(
      particle.x,
      particle.y,
      0,
      particle.x,
      particle.y,
      particle.radius * 5
    );
    gradient.addColorStop(0, `rgba(238, 131, 74, ${particle.alpha})`);
    gradient.addColorStop(1, "rgba(238, 131, 74, 0)");
    context.fillStyle = gradient;
    context.beginPath();
    context.arc(particle.x, particle.y, particle.radius * 5, 0, Math.PI * 2);
    context.fill();
  }

  if (!reducedMotion.matches) {
    particleState.animationFrame = window.requestAnimationFrame(drawParticleFrame);
  }
}

function initParticles() {
  if (!dom.particleCanvas) return;
  const start = () => {
    if (particleState.animationFrame) {
      window.cancelAnimationFrame(particleState.animationFrame);
      particleState.animationFrame = null;
    }
    resizeParticleCanvas();
    drawParticleFrame();
  };
  start();
  window.addEventListener("resize", start);
  particleState.reducedMotion.addEventListener("change", start);
}

function setStatus(text, tone = "neutral") {
  dom.heroStatus.textContent = text;
  dom.heroStatus.dataset.tone = tone;
}

function taskStatusClass(record) {
  if (!record) return "status-idle";
  if (record.status === "running") return "status-running";
  if (record.status === "success") return "status-success";
  if (record.status === "failed") return "status-failed";
  return "status-idle";
}

function taskStatusLabel(record) {
  if (!record) return "idle";
  return record.status || "idle";
}

function renderTaskCards(tasks, launchd) {
  const items = Object.values(tasks).map((task) => {
    const record = task.last_run;
    const launchdInfo = launchd[task.task];
    const runLabel = task.running ? "Выполняется…" : "Запустить";
    const disabled = task.running ? "disabled" : "";
    const logHref = record ? `/api/job-log/${encodeURIComponent(record.job_id)}` : "";
    const timestamp = record?.status === "running"
      ? `started ${formatDate(record.started_at)}`
      : record?.finished_at
        ? `finished ${formatDate(record.finished_at)}`
        : "ещё не запускалось";
    return `
      <article class="task-card ${task.running ? "task-card-running" : ""}" data-accent="${escapeHtml(task.accent)}">
        <div class="task-top">
          <div>
            <div class="task-title">${escapeHtml(task.label)}</div>
            <p class="task-text">${escapeHtml(task.description)}</p>
          </div>
          <span class="status-pill ${taskStatusClass(record)}">${escapeHtml(taskStatusLabel(record))}</span>
        </div>
        <div class="task-meta">
          <span class="meta-pill">${launchdInfo?.loaded ? "launchd loaded" : "launchd missing"}</span>
          <span class="meta-pill">${escapeHtml(timestamp)}</span>
          ${record?.exit_code != null ? `<span class="meta-pill">exit ${escapeHtml(record.exit_code)}</span>` : ""}
        </div>
        <div class="task-actions">
          <button class="task-button" data-accent="${escapeHtml(task.accent)}" data-task="${escapeHtml(task.task)}" type="button" ${disabled}>${runLabel}</button>
          ${logHref ? `<a class="ghost-link" href="${logHref}" target="_blank" rel="noreferrer">job log</a>` : ""}
        </div>
      </article>
    `;
  });

  dom.taskGrid.innerHTML = items.join("");
  dom.taskGrid.querySelectorAll("[data-task]").forEach((button) => {
    button.addEventListener("click", () => runTask(button.dataset.task));
  });
}

function analyzeLogs(logs) {
  const allErrorLines = [];
  const byKey = {};

  for (const [key, payload] of Object.entries(logs || {})) {
    const lines = (payload?.lines || []).map((line, index) => ({
      key,
      index,
      line,
      suspicious: LOG_ERROR_PATTERN.test(line),
    }));
    const errorLines = lines.filter((item) => item.suspicious);
    byKey[key] = {
      path: payload?.path || "—",
      lines,
      errorLines,
    };
    errorLines.forEach((item) => {
      allErrorLines.push({
        source: key,
        line: item.line,
      });
    });
  }

  return {
    byKey,
    allErrorLines: allErrorLines.slice(-30).reverse(),
    totalErrors: allErrorLines.length,
  };
}

function buildAlerts(data, logSignals) {
  const alerts = [];
  const metrics = data?.snapshot?.metrics || {};
  const snapshotDate = parseDate(metrics.generated_at);
  const snapshotAgeMinutes = minutesBetween(snapshotDate);
  const runningTasks = Object.values(data?.jobs?.by_task || {}).filter((task) => task.running);
  const failedTasks = Object.values(data?.jobs?.by_task || {}).filter((task) => task.last_run?.status === "failed");
  const unloadedLaunchd = Object.values(data?.launchd || {}).filter((item) => !item.loaded);

  if (!snapshotDate) {
    alerts.push({
      severity: "error",
      title: "Snapshot отсутствует",
      message: "Файл snapshot ещё не создан. Метрики и таблицы могут быть неактуальны.",
    });
  } else if ((snapshotAgeMinutes || 0) > STALE_SNAPSHOT_MINUTES) {
    alerts.push({
      severity: "warning",
      title: "Snapshot устарел",
      message: `Возраст snapshot: ${formatAgeLabel(snapshotAgeMinutes)}.`,
    });
  }

  if (!data?.downloads?.length) {
    alerts.push({
      severity: "warning",
      title: "Нет экспортов",
      message: "Каталог exports пуст или не содержит основных артефактов.",
    });
  }

  if (!toNumber(metrics.active_negotiations) && data?.downloads?.length) {
    alerts.push({
      severity: "warning",
      title: "Нет активных откликов",
      message: "После последнего экспорта список активных переговоров пуст.",
    });
  }

  runningTasks.forEach((task) => {
    alerts.push({
      severity: "info",
      title: `Task running: ${task.label}`,
      message: `Задача выполняется с ${formatDate(task.last_run?.started_at)}.`,
      href: task.last_run?.job_id ? `/api/job-log/${encodeURIComponent(task.last_run.job_id)}` : "",
    });
  });

  failedTasks.forEach((task) => {
    alerts.push({
      severity: "error",
      title: `Task failed: ${task.label}`,
      message: `Последний запуск завершился ошибкой ${formatDate(task.last_run?.finished_at)}.`,
      href: task.last_run?.job_id ? `/api/job-log/${encodeURIComponent(task.last_run.job_id)}` : "",
    });
  });

  unloadedLaunchd.forEach((item) => {
    alerts.push({
      severity: "warning",
      title: `launchd agent missing: ${item.label}`,
      message: "Агент не найден в списке loaded services.",
    });
  });

  if (logSignals.totalErrors) {
    alerts.push({
      severity: "error",
      title: "Подозрительные строки в логах",
      message: `Найдено ${formatNumber(logSignals.totalErrors)} строк с ERROR/Exception/failed.`,
    });
  }

  return alerts;
}

function buildHealthSummary(data, alerts, logSignals) {
  const metrics = data?.snapshot?.metrics || {};
  const uiDate = parseDate(data?.generated_at);
  const snapshotDate = parseDate(metrics.generated_at);
  const historyRows = sortByDateDesc(data?.history || [], "generated_at");
  const latestHistory = historyRows[0];
  const runningTasks = Object.values(data?.jobs?.by_task || {}).filter((task) => task.running);
  const failedJobs = (data?.jobs?.history || []).filter((job) => job.status === "failed").length;
  const loadedLaunchd = Object.values(data?.launchd || {}).filter((item) => item.loaded).length;
  const totalLaunchd = Object.keys(data?.launchd || {}).length;

  let status = "OK";
  let tone = "ok";
  if (runningTasks.length) {
    status = "Running";
    tone = "info";
  }
  if (alerts.some((alert) => alert.severity === "warning")) {
    status = "Attention";
    tone = "warning";
  }
  if ((minutesBetween(snapshotDate) || 0) > STALE_SNAPSHOT_MINUTES || !snapshotDate) {
    status = "Stale";
    tone = "warning";
  }
  if (alerts.some((alert) => alert.severity === "error")) {
    status = "Failed";
    tone = "danger";
  }
  if (runningTasks.length && tone !== "danger") {
    status = "Running";
    tone = "info";
  }

  return {
    status,
    tone,
    uiUpdatedAt: uiDate,
    uiAge: formatAgeLabel(uiDate),
    snapshotUpdatedAt: snapshotDate,
    snapshotAge: formatAgeLabel(snapshotDate),
    exportGeneratedAt: latestHistory?.generated_at || metrics.generated_at || "",
    exportAge: formatAgeLabel(latestHistory?.generated_at || metrics.generated_at || ""),
    runningLabel: runningTasks.length ? runningTasks.map((task) => task.label).join(", ") : "нет",
    failedJobs,
    launchdLoaded: loadedLaunchd,
    launchdTotal: totalLaunchd,
    warningCount: alerts.length,
    logErrorCount: logSignals.totalErrors,
  };
}

function renderHealth(health, data) {
  dom.healthHero.innerHTML = `
    <div class="health-status-card health-${escapeHtml(health.tone)}">
      <span class="health-label">Общий статус</span>
      <strong>${escapeHtml(health.status)}</strong>
      <span>${escapeHtml(`UI updated ${health.uiAge}`)}</span>
    </div>
    <div class="health-highlights">
      <div class="health-highlight">
        <span>Snapshot age</span>
        <strong>${escapeHtml(health.snapshotAge)}</strong>
      </div>
      <div class="health-highlight">
        <span>Export age</span>
        <strong>${escapeHtml(health.exportAge)}</strong>
      </div>
      <div class="health-highlight">
        <span>Running now</span>
        <strong>${escapeHtml(health.runningLabel)}</strong>
      </div>
      <div class="health-highlight">
        <span>Launchd</span>
        <strong>${escapeHtml(`${health.launchdLoaded}/${health.launchdTotal}`)}</strong>
      </div>
    </div>
  `;

  dom.healthMetrics.innerHTML = [
    metricCard("Active negotiations", formatNumber(data?.snapshot?.metrics?.active_negotiations || 0)),
    metricCard("Employers", formatNumber(data?.snapshot?.metrics?.distinct_employers || 0)),
    metricCard("Contacts", formatNumber(data?.snapshot?.metrics?.contacts_total || 0)),
    metricCard("Failed jobs", formatNumber(health.failedJobs)),
    metricCard("Warnings", formatNumber(health.warningCount), `${formatNumber(health.logErrorCount)} log hits`),
  ].join("");

  const items = [
    ["Поиск", data.config.search || "—"],
    ["Ответы", data.config.reply_only_invitations ? "Только приглашения" : "Все сообщения"],
    ["UI URL", data.config.ui_url || "—"],
    ["Snapshot", formatDate(health.snapshotUpdatedAt)],
    ["Последний export", formatDate(health.exportGeneratedAt)],
    ["Export dir", data.config.export_dir || "—"],
  ];

  dom.metaRow.innerHTML = items.map(([label, value]) => `
    <div class="meta-tile">
      <strong>${escapeHtml(label)}</strong>
      <span>${escapeHtml(value)}</span>
    </div>
  `).join("");
}

function renderAlerts(alerts) {
  dom.alertSummary.textContent = `${alerts.length} alerts`;
  if (!alerts.length) {
    dom.alertList.innerHTML = `<div class="alert-card severity-ok"><strong>OK</strong><span>Критичных предупреждений не найдено.</span></div>`;
    return;
  }

  dom.alertList.innerHTML = alerts.map((alert) => `
    <article class="alert-card severity-${escapeHtml(alert.severity)}">
      <div class="alert-copy">
        <strong>${escapeHtml(alert.title)}</strong>
        <span>${escapeHtml(alert.message)}</span>
      </div>
      ${alert.href ? `<a class="text-link" href="${escapeHtml(alert.href)}" target="_blank" rel="noreferrer">job log</a>` : ""}
    </article>
  `).join("");
}

function renderJobMonitor(jobs, launchd) {
  const byTask = Object.values(jobs?.by_task || {});
  dom.jobSummaryGrid.innerHTML = byTask.map((task) => {
    const record = task.last_run;
    const launchdInfo = launchd?.[task.task];
    return `
      <div class="job-summary-card ${task.running ? "job-summary-running" : ""}">
        <div class="job-summary-top">
          <strong>${escapeHtml(task.label)}</strong>
          <span class="status-pill ${taskStatusClass(record)}">${escapeHtml(taskStatusLabel(record))}</span>
        </div>
        <div class="job-summary-meta">
          <span>${escapeHtml(record?.started_at ? `started ${formatDate(record.started_at)}` : "ещё не запускалось")}</span>
          <span>${escapeHtml(launchdInfo?.loaded ? "launchd loaded" : "launchd missing")}</span>
          ${record?.exit_code != null ? `<span>${escapeHtml(`exit ${record.exit_code}`)}</span>` : ""}
        </div>
      </div>
    `;
  }).join("");

  renderTableRows(dom.jobMonitorTable, byTask, [
    (task) => escapeHtml(task.task),
    (task) => `<span class="status-pill ${taskStatusClass(task.last_run)}">${escapeHtml(taskStatusLabel(task.last_run))}</span>`,
    (task) => escapeHtml(formatDate(task.last_run?.started_at)),
    (task) => escapeHtml(formatDate(task.last_run?.finished_at)),
    (task) => escapeHtml(task.last_run?.exit_code ?? "—"),
    (task) => task.last_run?.job_id
      ? `<a class="text-link" href="/api/job-log/${encodeURIComponent(task.last_run.job_id)}" target="_blank" rel="noreferrer">log</a>`
      : "—",
  ]);

  renderTableRows(dom.jobHistoryTable, jobs?.history || [], [
    (record) => `<code>${escapeHtml(record.job_id || "—")}</code>`,
    (record) => escapeHtml(record.task || "—"),
    (record) => `<span class="status-pill ${taskStatusClass(record)}">${escapeHtml(taskStatusLabel(record))}</span>`,
    (record) => escapeHtml(formatDate(record.started_at)),
    (record) => escapeHtml(formatDate(record.finished_at)),
    (record) => escapeHtml(record.exit_code ?? "—"),
    (record) => record.job_id
      ? `<a class="text-link" href="/api/job-log/${encodeURIComponent(record.job_id)}" target="_blank" rel="noreferrer">log</a>`
      : "—",
  ]);
}

function drawHistoryChart(history) {
  const rows = history.slice(-18);
  if (!rows.length) {
    dom.historyChart.innerHTML = "";
    dom.historyStrip.innerHTML = `<div class="history-chip"><strong>История пуста</strong><span>Запусти export для первой точки.</span></div>`;
    return;
  }

  const width = 840;
  const height = 260;
  const padding = 28;
  const values = rows.map((row) => Number(row.active_negotiations || 0));
  const max = Math.max(...values, 1);
  const stepX = rows.length === 1 ? width / 2 : (width - padding * 2) / (rows.length - 1);
  const coords = rows.map((row, index) => {
    const x = padding + index * stepX;
    const y = height - padding - ((Number(row.active_negotiations || 0) / max) * (height - padding * 2));
    return { row, x, y };
  });

  const linePath = coords.map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`).join(" ");
  const areaPath = `${linePath} L ${coords.at(-1).x} ${height - padding} L ${coords[0].x} ${height - padding} Z`;
  const dots = coords.map((point) => `
    <circle cx="${point.x}" cy="${point.y}" r="4" fill="#ff8c42"></circle>
  `).join("");
  const labels = coords.map((point) => `
    <text x="${point.x}" y="${height - 8}" text-anchor="middle" fill="rgba(155, 164, 176, 0.82)" font-size="11">
      ${escapeHtml(formatDate(point.row.generated_at))}
    </text>
  `).join("");

  dom.historyChart.innerHTML = `
    <defs>
      <linearGradient id="historyArea" x1="0" x2="0" y1="0" y2="1">
        <stop offset="0%" stop-color="rgba(255, 140, 66, 0.30)"></stop>
        <stop offset="100%" stop-color="rgba(255, 140, 66, 0.02)"></stop>
      </linearGradient>
    </defs>
    <path d="${areaPath}" fill="url(#historyArea)"></path>
    <path d="${linePath}" fill="none" stroke="#ff8c42" stroke-width="3" stroke-linecap="round"></path>
    ${dots}
    ${labels}
  `;

  dom.historyStrip.innerHTML = rows.slice(-4).reverse().map((row) => `
    <div class="history-chip">
      <strong>${escapeHtml(formatDate(row.generated_at))}</strong>
      <span>${escapeHtml(`${formatNumber(row.active_negotiations)} active · ${formatNumber(row.distinct_employers)} employers`)}</span>
    </div>
  `).join("");
}

function renderStateBars(stateCounts, total) {
  const entries = Object.entries(stateCounts || {});
  if (!entries.length) {
    dom.stateBars.innerHTML = `<div class="bar-row"><div class="bar-label"><span>Нет данных</span><span>0</span></div><div class="bar-track"><div class="bar-fill" style="width: 0%"></div></div></div>`;
    return;
  }
  const max = Math.max(...entries.map(([, value]) => Number(value) || 0), 1);
  dom.stateBars.innerHTML = entries
    .sort((a, b) => Number(b[1]) - Number(a[1]))
    .map(([stateName, value]) => `
      <div class="bar-row">
        <div class="bar-label">
          <span>${escapeHtml(stateName)}</span>
          <strong>${escapeHtml(`${formatNumber(value)} · ${formatPercent(value, total)}`)}</strong>
        </div>
        <div class="bar-track">
          <div class="bar-fill" style="width: ${Math.max((toNumber(value) / max) * 100, 2)}%"></div>
        </div>
      </div>
    `).join("");
}

function renderPipeline(data) {
  const metrics = data?.snapshot?.metrics || {};
  const historyRows = sortByDateDesc(data?.history || [], "generated_at");
  const latest = historyRows[0] || {};
  const previous = historyRows[1] || {};
  const total = toNumber(metrics.active_negotiations);
  const stateCounts = metrics.state_counts || {};

  dom.pipelineMetrics.innerHTML = [
    metricCard("Активные отклики", formatNumber(total), `delta ${formatDelta(toNumber(latest.active_negotiations) - toNumber(previous.active_negotiations))}`),
    metricCard("Работодатели", formatNumber(metrics.distinct_employers || 0), `delta ${formatDelta(toNumber(latest.distinct_employers) - toNumber(previous.distinct_employers))}`),
    metricCard("Контакты", formatNumber(metrics.contacts_total || 0)),
    metricCard("Пропуски", formatNumber(metrics.skipped_total || 0)),
    metricCard("Invitations", formatNumber(stateCounts.Invitation || stateCounts.invitation || 0), formatPercent(stateCounts.Invitation || stateCounts.invitation || 0, total)),
    metricCard("Interviews", formatNumber(stateCounts.Interview || stateCounts.interview || 0), formatPercent(stateCounts.Interview || stateCounts.interview || 0, total)),
    metricCard("Responses", formatNumber(stateCounts.Response || stateCounts.response || 0), formatPercent(stateCounts.Response || stateCounts.response || 0, total)),
    metricCard("Discarded", formatNumber(stateCounts.Discard || stateCounts.discard || 0), formatPercent(stateCounts.Discard || stateCounts.discard || 0, total)),
  ].join("");

  drawHistoryChart(data.history || []);
  renderStateBars(metrics.state_counts || {}, total);
}

function getNegotiationRows(data) {
  return sortByDateDesc(data?.snapshot?.active_negotiations || [], "updated_at");
}

function getFilteredNegotiations(rows) {
  const query = state.negotiationQuery.trim().toLowerCase();
  return rows.filter((row) => {
    const stateMatch = state.negotiationStateFilter === "all" || row.state === state.negotiationStateFilter;
    const queryMatch = !query
      || String(row.vacancy_name || "").toLowerCase().includes(query)
      || String(row.employer_name || "").toLowerCase().includes(query)
      || String(row.resume_title || "").toLowerCase().includes(query);
    return stateMatch && queryMatch;
  });
}

function renderNegotiationControls(data, filteredCount) {
  const rows = getNegotiationRows(data);
  const stateCounts = data?.snapshot?.metrics?.state_counts || {};
  const buttons = [
    { key: "all", label: "Все", total: rows.length },
    ...Object.entries(stateCounts)
      .sort((left, right) => toNumber(right[1]) - toNumber(left[1]))
      .map(([key, total]) => ({ key, label: key, total })),
  ];

  dom.negotiationControls.innerHTML = `
    <div class="filter-row">
      ${buttons.map((item) => `
        <button class="filter-chip ${state.negotiationStateFilter === item.key ? "active" : ""}" type="button" data-negotiation-state="${escapeHtml(item.key)}">
          <span>${escapeHtml(item.label)}</span>
          <strong>${escapeHtml(formatNumber(item.total))}</strong>
        </button>
      `).join("")}
    </div>
    <label class="search-field">
      <span>Поиск по работодателю, вакансии или резюме</span>
      <input type="search" placeholder="Сбер, Java, Kotlin, QA..." value="${escapeHtml(state.negotiationQuery)}" data-negotiation-query>
    </label>
    <div class="mini-note">Показано ${escapeHtml(formatNumber(filteredCount))} записей</div>
  `;
}

function renderMainNegotiations(data) {
  const rows = getNegotiationRows(data);
  const filtered = getFilteredNegotiations(rows);
  renderNegotiationControls(data, filtered.length);

  dom.negotiationSummary.innerHTML = `
    <span class="summary-pill summary-pill-strong"><strong>${escapeHtml(formatNumber(rows.length))}</strong><span>всего</span></span>
    <span class="summary-pill"><strong>${escapeHtml(formatNumber(filtered.length))}</strong><span>после фильтра</span></span>
  `;

  renderTableRows(dom.negotiationsTable, filtered, [
    (row) => escapeHtml(formatDate(row.updated_at)),
    (row) => escapeHtml(formatDate(row.created_at)),
    (row) => `<span class="state-badge">${escapeHtml(row.state || "—")}</span>`,
    (row) => escapeHtml(row.employer_name || "—"),
    (row) => row.vacancy_url
      ? `<a class="vacancy-link" href="${escapeHtml(row.vacancy_url)}" target="_blank" rel="noreferrer">${escapeHtml(row.vacancy_name || "—")}</a>`
      : escapeHtml(row.vacancy_name || "—"),
    (row) => escapeHtml(row.resume_title || row.resume_id || "—"),
  ]);
}

function renderErrorList(logSignals) {
  dom.errorSummary.textContent = `${formatNumber(logSignals.totalErrors)} lines`;
  if (!logSignals.allErrorLines.length) {
    dom.errorList.innerHTML = `<div class="artifact-empty artifact-empty-compact">Подозрительных строк в логах не найдено.</div>`;
    return;
  }

  dom.errorList.innerHTML = logSignals.allErrorLines.slice(0, 12).map((item) => `
    <article class="error-item">
      <span class="kind-pill">${escapeHtml(item.source)}</span>
      <code>${escapeHtml(item.line)}</code>
    </article>
  `).join("");
}

function renderLogBox(target, logData, mode) {
  const items = mode === "errors" ? logData.errorLines : logData.lines;
  if (!items.length) {
    target.innerHTML = `<div class="log-line log-line-muted">Нет строк для отображения.</div>`;
    return;
  }
  target.innerHTML = items.map((item) => `
    <div class="log-line ${item.suspicious ? "log-line-error" : ""}">${escapeHtml(item.line)}</div>
  `).join("");
}

function renderLogs(logs, logSignals) {
  dom.hhLogPath.textContent = logs.hh.path || "—";
  dom.launchdLogPath.textContent = logs.launchd.path || "—";
  renderLogBox(dom.hhLogBox, logSignals.byKey.hh || { lines: [], errorLines: [] }, state.logFilters.hh);
  renderLogBox(dom.launchdLogBox, logSignals.byKey.launchd || { lines: [], errorLines: [] }, state.logFilters.launchd);
}

function getPrimaryExports(downloads) {
  const byPath = new Map(
    downloads.map((item) => [
      String(item.href || "").replace(/^\/exports\//, ""),
      item,
    ])
  );

  return PRIMARY_EXPORTS.filter((item) => byPath.has(item.path)).map((item) => ({
    ...item,
    href: byPath.get(item.path).href,
  }));
}

function getCurrentPrimaryExports() {
  return getPrimaryExports(state.data?.downloads || []);
}

function ensureSelectedExport(primaryExports) {
  if (!primaryExports.length) {
    state.selectedExportPath = null;
    return null;
  }
  if (!primaryExports.some((item) => item.path === state.selectedExportPath)) {
    state.selectedExportPath = primaryExports[0].path;
  }
  return primaryExports.find((item) => item.path === state.selectedExportPath) || primaryExports[0];
}

function renderDownloads(primaryExports) {
  if (!primaryExports.length) {
    dom.downloadList.innerHTML = `<div class="download-item">Экспортов пока нет. Запусти "Обновить статистику".</div>`;
    return;
  }
  dom.downloadList.innerHTML = primaryExports.map((item) => `
    <div class="download-item">
      <div class="download-main">
        <strong>${escapeHtml(item.label)}</strong>
        <span>${escapeHtml(item.description)}</span>
      </div>
      <div class="download-actions">
        <button class="ghost-link ghost-link-button" type="button" data-export-select="${escapeHtml(item.path)}">Открыть в Export Lab</button>
        <a href="${escapeHtml(item.href)}" target="_blank" rel="noreferrer">Файл</a>
      </div>
    </div>
  `).join("");
}

function renderExportNav(primaryExports) {
  dom.exportNav.innerHTML = primaryExports.map((item) => `
    <button class="export-nav-item ${state.selectedExportPath === item.path ? "active" : ""}" type="button" data-export-select="${escapeHtml(item.path)}">
      <span class="export-nav-label">${escapeHtml(item.label)}</span>
      <span class="export-nav-path">${escapeHtml(item.path)}</span>
    </button>
  `).join("");
}

function renderExportToolbar(item) {
  dom.exportToolbar.innerHTML = item
    ? `
      <a class="ghost-link" href="${escapeHtml(item.href)}" target="_blank" rel="noreferrer">Открыть файл</a>
      <a class="ghost-link" href="${escapeHtml(item.href)}" download>Скачать</a>
    `
    : "";
}

function renderInsightMetrics(items) {
  return `
    <div class="export-metric-grid">
      ${items.map((item) => `
        <div class="export-metric-card">
          <span class="export-metric-label">${escapeHtml(item.label)}</span>
          <strong class="export-metric-value">${escapeHtml(item.value)}</strong>
          ${item.note ? `<span class="export-metric-note">${escapeHtml(item.note)}</span>` : ""}
        </div>
      `).join("")}
    </div>
  `;
}

function renderBarList(rows, { labelKey, valueKey, totalBase = 0, limit = rows.length }) {
  const visibleRows = rows.slice(0, limit);
  const maxValue = Math.max(...visibleRows.map((row) => toNumber(row[valueKey])), 1);
  return `
    <div class="export-bars">
      ${visibleRows.map((row) => {
        const value = toNumber(row[valueKey]);
        const share = totalBase ? formatPercent(value, totalBase) : "";
        const width = `${Math.max((value / maxValue) * 100, 3)}%`;
        return `
          <div class="export-bar-row">
            <div class="export-bar-top">
              <strong>${escapeHtml(row[labelKey] || "—")}</strong>
              <span>${escapeHtml(formatNumber(value))}${share ? ` · ${escapeHtml(share)}` : ""}</span>
            </div>
            <div class="export-bar-track">
              <div class="export-bar-fill" style="width: ${width}"></div>
            </div>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

function renderStageTable(headers, rows, { emptyMessage = "Пока нет данных.", minWidth = 780 } = {}) {
  if (!rows.length) {
    return `<div class="artifact-empty artifact-empty-compact">${escapeHtml(emptyMessage)}</div>`;
  }
  return `
    <div class="table-wrap export-table-wrap">
      <table style="min-width: ${minWidth}px">
        <thead>
          <tr>${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join("")}</tr>
        </thead>
        <tbody>
          ${rows.map((cells) => `<tr>${cells.map((cell) => `<td>${cell}</td>`).join("")}</tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function renderDashboardStage(item, data) {
  const metrics = data?.snapshot?.metrics || {};
  return `
    ${renderInsightMetrics([
      { label: "Активные отклики", value: formatNumber(metrics.active_negotiations || 0) },
      { label: "Работодатели", value: formatNumber(metrics.distinct_employers || 0) },
      { label: "Контакты", value: formatNumber(metrics.contacts_total || 0) },
      { label: "Snapshot", value: metrics.generated_at_human || "—" },
    ])}
    <div class="export-surface">
      <div class="preview-note">HTML-артефакт встроен во фрейм.</div>
      <iframe class="artifact-frame export-frame" src="${escapeHtml(item.href)}" title="${escapeHtml(item.title)}"></iframe>
    </div>
  `;
}

function renderNegotiationsCsvStage(data) {
  const rows = getNegotiationRows(data);
  const filtered = getFilteredNegotiations(rows);
  return `
    ${renderInsightMetrics([
      { label: "Всего строк", value: formatNumber(rows.length) },
      { label: "После фильтра", value: formatNumber(filtered.length) },
      { label: "Работодатели", value: formatNumber(data?.snapshot?.metrics?.distinct_employers || 0) },
      { label: "Последнее обновление", value: formatDate(data?.snapshot?.metrics?.latest_negotiation_updated_at) },
    ])}
    <div class="export-surface">
      ${renderNegotiationControlsFragment(data, filtered.length)}
      ${renderStageTable(
        ["Обновлено", "Создано", "Статус", "Работодатель", "Вакансия", "Резюме"],
        filtered.slice(0, 80).map((row) => [
          escapeHtml(formatDate(row.updated_at)),
          escapeHtml(formatDate(row.created_at)),
          `<span class="state-badge">${escapeHtml(row.state || "—")}</span>`,
          escapeHtml(row.employer_name || "—"),
          row.vacancy_url
            ? `<a class="vacancy-link" href="${escapeHtml(row.vacancy_url)}" target="_blank" rel="noreferrer">${escapeHtml(row.vacancy_name || "—")}</a>`
            : escapeHtml(row.vacancy_name || "—"),
          escapeHtml(row.resume_title || row.resume_id || "—"),
        ]),
        { emptyMessage: "По текущему фильтру откликов нет.", minWidth: 980 }
      )}
    </div>
  `;
}

function renderNegotiationControlsFragment(data, filteredCount) {
  const rows = getNegotiationRows(data);
  const stateCounts = data?.snapshot?.metrics?.state_counts || {};
  const buttons = [
    { key: "all", label: "Все", total: rows.length },
    ...Object.entries(stateCounts)
      .sort((left, right) => toNumber(right[1]) - toNumber(left[1]))
      .map(([key, total]) => ({ key, label: key, total })),
  ];

  return `
    <div class="export-controls">
      <div class="filter-row">
        ${buttons.map((item) => `
          <button class="filter-chip ${state.negotiationStateFilter === item.key ? "active" : ""}" type="button" data-negotiation-state="${escapeHtml(item.key)}">
            <span>${escapeHtml(item.label)}</span>
            <strong>${escapeHtml(formatNumber(item.total))}</strong>
          </button>
        `).join("")}
      </div>
      <label class="search-field">
        <span>Поиск по вакансии, работодателю или резюме</span>
        <input type="search" placeholder="СБЕР, Java, Kotlin, QA…" value="${escapeHtml(state.negotiationQuery)}" data-negotiation-query>
      </label>
      <div class="export-inline-note">Показано ${escapeHtml(formatNumber(filteredCount))} записей.</div>
    </div>
  `;
}

function renderNegotiationsJsonStage(data) {
  const rows = getNegotiationRows(data);
  const sampleRows = rows.slice(0, 6);
  const keys = sampleRows.flatMap((row) => Object.keys(row || {})).filter((key, index, allKeys) => allKeys.indexOf(key) === index);
  const previewJson = JSON.stringify(sampleRows, null, 2);
  return `
    ${renderInsightMetrics([
      { label: "JSON records", value: formatNumber(rows.length) },
      { label: "Полей в schema", value: formatNumber(keys.length) },
      { label: "Первый status", value: sampleRows[0]?.state || "—" },
      { label: "Первый employer", value: sampleRows[0]?.employer_name || "—" },
    ])}
    <div class="export-stage-columns">
      <section class="export-surface">
        <h3 class="export-section-title">Schema и sample records</h3>
        <div class="artifact-summary-inline">${keys.map((key) => `<span class="meta-pill">${escapeHtml(key)}</span>`).join("")}</div>
        <div class="export-sample-list">
          ${sampleRows.map((row) => `
            <article class="export-sample-card">
              <strong>${escapeHtml(row.vacancy_name || "—")}</strong>
              <span>${escapeHtml(row.employer_name || "—")}</span>
              <span>${escapeHtml(row.state || "—")} · ${escapeHtml(formatDate(row.updated_at))}</span>
            </article>
          `).join("")}
        </div>
      </section>
      <section class="export-surface">
        <h3 class="export-section-title">Raw preview</h3>
        <pre class="artifact-code"><code>${escapeHtml(previewJson)}</code></pre>
      </section>
    </div>
  `;
}

function renderSnapshotStage(data) {
  const metrics = data?.snapshot?.metrics || {};
  const recentContacts = data?.snapshot?.sqlite_stats?.recent_contacts || [];
  const recentSkipped = data?.snapshot?.sqlite_stats?.recent_skipped || [];
  const snapshotPreview = JSON.stringify(
    { metrics, recent_contacts: recentContacts.slice(0, 3), recent_skipped: recentSkipped.slice(0, 3) },
    null,
    2
  );
  return `
    ${renderInsightMetrics([
      { label: "Snapshot ID", value: metrics.snapshot_id || "—" },
      { label: "Активные", value: formatNumber(metrics.active_negotiations || 0) },
      { label: "Контакты", value: formatNumber(metrics.contacts_total || 0) },
      { label: "Пропуски", value: formatNumber(metrics.skipped_total || 0) },
    ])}
    <div class="export-stage-columns">
      <section class="export-surface">
        <h3 class="export-section-title">Статусы и top employers</h3>
        ${renderBarList(Object.entries(metrics.state_counts || {}).map(([stateName, total]) => ({ stateName, total })), {
          labelKey: "stateName",
          valueKey: "total",
          totalBase: metrics.active_negotiations || 0,
          limit: 8,
        })}
        <div class="export-divider"></div>
        ${renderBarList(metrics.top_employers || [], {
          labelKey: "employer_name",
          valueKey: "total",
          totalBase: metrics.active_negotiations || 0,
          limit: 10,
        })}
      </section>
      <section class="export-surface">
        <h3 class="export-section-title">Raw snapshot preview</h3>
        <pre class="artifact-code"><code>${escapeHtml(snapshotPreview)}</code></pre>
      </section>
    </div>
  `;
}

function renderStateCountsStage(data) {
  const metrics = data?.snapshot?.metrics || {};
  const rows = Object.entries(metrics.state_counts || {}).map(([stateName, total]) => ({ stateName, total })).sort((left, right) => toNumber(right.total) - toNumber(left.total));
  return `
    ${renderInsightMetrics([
      { label: "Всего статусов", value: formatNumber(rows.length) },
      { label: "Активные отклики", value: formatNumber(metrics.active_negotiations || 0) },
      { label: "Top state", value: rows[0]?.stateName || "—", note: rows[0] ? formatNumber(rows[0].total) : "" },
    ])}
    <div class="export-surface">
      ${renderBarList(rows, { labelKey: "stateName", valueKey: "total", totalBase: metrics.active_negotiations || 0 })}
    </div>
  `;
}

function renderEmployersStage(data) {
  const metrics = data?.snapshot?.metrics || {};
  const rows = [...(metrics.top_employers || [])];
  const tableRows = rows.slice(0, 20).map((row, index) => [
    escapeHtml(String(index + 1)),
    escapeHtml(row.employer_name || "—"),
    escapeHtml(formatNumber(row.total)),
    escapeHtml(formatPercent(row.total, metrics.active_negotiations || 0)),
  ]);
  return `
    ${renderInsightMetrics([
      { label: "Работодатели", value: formatNumber(metrics.distinct_employers || 0) },
      { label: "Top employer", value: rows[0]?.employer_name || "—", note: rows[0] ? formatNumber(rows[0].total) : "" },
      { label: "Активные отклики", value: formatNumber(metrics.active_negotiations || 0) },
    ])}
    <div class="export-stage-columns">
      <section class="export-surface">
        <h3 class="export-section-title">Рейтинг по активным откликам</h3>
        ${renderBarList(rows, {
          labelKey: "employer_name",
          valueKey: "total",
          totalBase: metrics.active_negotiations || 0,
          limit: 12,
        })}
      </section>
      <section class="export-surface">
        <h3 class="export-section-title">Таблица лидеров</h3>
        ${renderStageTable(["#", "Работодатель", "Отклики", "Доля"], tableRows, { emptyMessage: "Работодателей пока нет.", minWidth: 540 })}
      </section>
    </div>
  `;
}

function renderResumesStage(data) {
  const metrics = data?.snapshot?.metrics || {};
  const rows = [...(metrics.resume_counts || [])];
  return `
    ${renderInsightMetrics([
      { label: "Резюме в работе", value: formatNumber(metrics.distinct_resumes || 0) },
      { label: "Всего откликов", value: formatNumber(metrics.active_negotiations || 0) },
      { label: "Основное резюме", value: rows[0]?.resume_title || "—" },
    ])}
    <div class="export-stage-columns">
      <section class="export-surface">
        <h3 class="export-section-title">Распределение по резюме</h3>
        ${rows.length
          ? renderBarList(rows, { labelKey: "resume_title", valueKey: "total", totalBase: metrics.active_negotiations || 0, limit: 10 })
          : `<div class="artifact-empty artifact-empty-compact">Данные по резюме пока не экспортированы.</div>`}
      </section>
      <section class="export-surface">
        <h3 class="export-section-title">Список резюме</h3>
        ${renderStageTable(
          ["Резюме", "Resume ID", "Отклики", "Доля"],
          rows.map((row) => [
            escapeHtml(row.resume_title || "—"),
            `<code>${escapeHtml(row.resume_id || "—")}</code>`,
            escapeHtml(formatNumber(row.total)),
            escapeHtml(formatPercent(row.total, metrics.active_negotiations || 0)),
          ]),
          { emptyMessage: "Данных по резюме пока нет.", minWidth: 680 }
        )}
      </section>
    </div>
  `;
}

function renderSkippedStage(data) {
  const rows = [...(data?.snapshot?.sqlite_stats?.skipped_by_reason || [])].sort((left, right) => toNumber(right.total) - toNumber(left.total));
  const totalSkipped = rows.reduce((sum, row) => sum + toNumber(row.total), 0);
  return `
    ${renderInsightMetrics([
      { label: "Причин", value: formatNumber(rows.length) },
      { label: "Всего пропусков", value: formatNumber(totalSkipped) },
      { label: "Top reason", value: rows[0]?.reason || "—", note: rows[0] ? formatNumber(rows[0].total) : "" },
    ])}
    <div class="export-surface">
      ${rows.length
        ? `
          ${renderBarList(rows, { labelKey: "reason", valueKey: "total", totalBase: totalSkipped })}
          <div class="export-divider"></div>
          ${renderStageTable(
            ["Причина", "Количество", "Доля"],
            rows.map((row) => [
              escapeHtml(row.reason || "—"),
              escapeHtml(formatNumber(row.total)),
              escapeHtml(formatPercent(row.total, totalSkipped)),
            ]),
            { emptyMessage: "Пропусков пока нет.", minWidth: 520 }
          )}
        `
        : `<div class="artifact-empty artifact-empty-compact">CSV пустой: причины пропусков не накопились.</div>`}
    </div>
  `;
}

function renderHistoryStage(data) {
  const rows = sortByDateDesc(data?.history || [], "generated_at");
  const latest = rows[0];
  const previous = rows[1];
  const latestActive = toNumber(latest?.active_negotiations);
  const previousActive = toNumber(previous?.active_negotiations);
  const latestEmployers = toNumber(latest?.distinct_employers);
  const previousEmployers = toNumber(previous?.distinct_employers);
  return `
    ${renderInsightMetrics([
      { label: "Запусков в истории", value: formatNumber(rows.length) },
      { label: "Активные сейчас", value: formatNumber(latestActive), note: `дельта ${formatDelta(latestActive - previousActive)}` },
      { label: "Работодатели", value: formatNumber(latestEmployers), note: `дельта ${formatDelta(latestEmployers - previousEmployers)}` },
      { label: "Последний экспорт", value: formatDate(latest?.generated_at) },
    ])}
    <div class="export-stage-columns">
      <section class="export-surface">
        <h3 class="export-section-title">Последние запуски</h3>
        ${renderBarList(rows.map((row) => ({ label: formatDate(row.generated_at), total: row.active_negotiations })), {
          labelKey: "label",
          valueKey: "total",
          limit: 8,
        })}
      </section>
      <section class="export-surface">
        <h3 class="export-section-title">История по запускам</h3>
        ${renderStageTable(
          ["Когда", "Активные", "Работодатели", "Контакты", "Top state", "Top employer"],
          rows.map((row) => [
            escapeHtml(formatDate(row.generated_at)),
            escapeHtml(formatNumber(row.active_negotiations)),
            escapeHtml(formatNumber(row.distinct_employers)),
            escapeHtml(formatNumber(row.contacts_total)),
            `<span class="state-badge">${escapeHtml(row.top_state || "—")}</span>`,
            escapeHtml(row.top_employer || "—"),
          ]),
          { emptyMessage: "История запусков пока пуста.", minWidth: 820 }
        )}
      </section>
    </div>
  `;
}

function renderExportStage(item, data) {
  if (!item) return `<div class="artifact-empty artifact-empty-compact">Главные экспорты пока не найдены.</div>`;
  if (item.mode === "dashboard") return renderDashboardStage(item, data);
  if (item.mode === "negotiations_csv") return renderNegotiationsCsvStage(data);
  if (item.mode === "negotiations_json") return renderNegotiationsJsonStage(data);
  if (item.mode === "snapshot") return renderSnapshotStage(data);
  if (item.mode === "state_counts") return renderStateCountsStage(data);
  if (item.mode === "employers") return renderEmployersStage(data);
  if (item.mode === "resumes") return renderResumesStage(data);
  if (item.mode === "skipped") return renderSkippedStage(data);
  if (item.mode === "history") return renderHistoryStage(data);
  return `<div class="artifact-empty artifact-empty-compact">Для этого экспорта интерактивный режим ещё не настроен.</div>`;
}

function renderExportStudio(primaryExports, data) {
  const selected = ensureSelectedExport(primaryExports);
  renderExportNav(primaryExports);
  renderExportToolbar(selected);

  if (!selected) {
    dom.exportStageTitle.textContent = "Интерактивный просмотр экспортов";
    dom.exportStageDescription.textContent = "Выбери один из главных артефактов, чтобы анализировать его прямо в UI.";
    dom.exportStage.innerHTML = `<div class="artifact-empty artifact-empty-compact">Экспортов пока нет. Сначала запусти сбор статистики.</div>`;
    return;
  }

  dom.exportStageTitle.textContent = selected.title;
  dom.exportStageDescription.textContent = selected.description;
  dom.exportStage.innerHTML = renderExportStage(selected, data);
}

function renderEmployers(topEmployers) {
  if (!topEmployers.length) {
    dom.employerBoard.innerHTML = `<div class="leader-row"><div class="leader-main"><strong>Нет данных</strong><span>Появятся после первого экспорта.</span></div></div>`;
    return;
  }
  dom.employerBoard.innerHTML = topEmployers.slice(0, 10).map((row) => `
    <div class="leader-row">
      <div class="leader-main">
        <strong>${escapeHtml(row.employer_name || "—")}</strong>
        <span>Активные переговоры в работе</span>
      </div>
      <div class="leader-value">${escapeHtml(formatNumber(row.total))}</div>
    </div>
  `).join("");
}

function renderTableRows(target, rows, columns) {
  if (!rows.length) {
    target.innerHTML = `<tr><td colspan="${columns.length}" class="empty-cell">Пока нет данных.</td></tr>`;
    return;
  }
  target.innerHTML = rows.map((row) => `<tr>${columns.map((column) => `<td>${column(row)}</td>`).join("")}</tr>`).join("");
}

function findArtifact(relativePath) {
  const items = state.data?.artifacts?.items || [];
  return items.find((item) => item.relative_path === relativePath) || null;
}

function getFilteredArtifacts(items) {
  const query = state.artifactQuery.trim().toLowerCase();
  return items.filter((item) => {
    const groupMatch = state.artifactFilter === "all" || item.group_key === state.artifactFilter;
    const queryMatch = !query
      || item.name.toLowerCase().includes(query)
      || item.relative_path.toLowerCase().includes(query)
      || item.kind_label.toLowerCase().includes(query);
    return groupMatch && queryMatch;
  });
}

function renderArtifactSummary(summary) {
  const groupPills = (summary.groups || []).map((group) => `
    <span class="summary-pill">
      <strong>${escapeHtml(group.total)}</strong>
      <span>${escapeHtml(group.label)}</span>
    </span>
  `).join("");
  dom.artifactSummary.innerHTML = `
    <span class="summary-pill summary-pill-strong"><strong>${escapeHtml(summary.total_files || 0)}</strong><span>файлов</span></span>
    <span class="summary-pill"><strong>${escapeHtml(summary.total_size_human || "0 B")}</strong><span>объём</span></span>
    ${groupPills}
  `;
}

function renderArtifactFilters(summary) {
  const buttons = [
    { key: "all", label: "Все", total: summary.total_files || 0 },
    ...((summary.groups || []).map((group) => ({ key: group.key, label: group.label, total: group.total }))),
  ];
  dom.artifactFilters.innerHTML = buttons.map((item) => `
    <button class="filter-chip ${state.artifactFilter === item.key ? "active" : ""}" type="button" data-filter="${escapeHtml(item.key)}">
      <span>${escapeHtml(item.label)}</span>
      <strong>${escapeHtml(item.total)}</strong>
    </button>
  `).join("");

  dom.artifactFilters.querySelectorAll("[data-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      state.artifactFilter = button.dataset.filter;
      renderArtifacts(state.data?.artifacts || { summary: {}, items: [] });
    });
  });
}

function renderArtifactList(items) {
  if (!items.length) {
    dom.artifactList.innerHTML = `<div class="artifact-empty artifact-empty-compact">По текущему фильтру файлов нет.</div>`;
    return;
  }
  dom.artifactList.innerHTML = items.map((item) => `
    <button class="artifact-item ${state.selectedArtifactPath === item.relative_path ? "active" : ""}" type="button" data-artifact="${escapeHtml(item.relative_path)}">
      <div class="artifact-item-top">
        <strong>${escapeHtml(item.name)}</strong>
        <span class="kind-pill">${escapeHtml(item.kind_label)}</span>
      </div>
      <div class="artifact-item-path">${escapeHtml(item.relative_path)}</div>
      <div class="artifact-item-meta">
        <span>${escapeHtml(item.group_label)}</span>
        <span>${escapeHtml(item.size_human)}</span>
        <span>${escapeHtml(formatDate(item.modified_at))}</span>
      </div>
    </button>
  `).join("");

  dom.artifactList.querySelectorAll("[data-artifact]").forEach((button) => {
    button.addEventListener("click", () => {
      selectArtifact(button.dataset.artifact);
    });
  });
}

function renderArtifactEmpty(message) {
  dom.artifactTitle.textContent = "Выбери артефакт";
  dom.artifactPath.textContent = "—";
  dom.artifactActions.innerHTML = "";
  dom.artifactMeta.innerHTML = "";
  dom.artifactPreview.innerHTML = `<div class="artifact-empty artifact-empty-compact">${escapeHtml(message)}</div>`;
}

function renderArtifactChrome(artifact) {
  if (!artifact) {
    renderArtifactEmpty("Файл не найден в текущем каталоге.");
    return;
  }
  dom.artifactTitle.textContent = artifact.name;
  dom.artifactPath.textContent = artifact.relative_path;
  dom.artifactMeta.innerHTML = [
    `<span class="meta-pill">${escapeHtml(artifact.group_label)}</span>`,
    `<span class="meta-pill">${escapeHtml(artifact.kind_label)}</span>`,
    `<span class="meta-pill">${escapeHtml(artifact.size_human)}</span>`,
    `<span class="meta-pill">${escapeHtml(formatDate(artifact.modified_at))}</span>`,
  ].join("");
  dom.artifactActions.innerHTML = `
    <a class="ghost-link" href="${escapeHtml(artifact.href)}" target="_blank" rel="noreferrer">Открыть файл</a>
    <a class="ghost-link" href="${escapeHtml(artifact.href)}" download>Скачать</a>
  `;
}

function renderPreviewTable(preview) {
  const headers = preview.headers || [];
  const rows = preview.rows || [];
  const note = preview.truncated
    ? `<div class="preview-note">Показаны первые ${escapeHtml(preview.preview_rows)} из ${escapeHtml(preview.total_rows)} строк.</div>`
    : `<div class="preview-note">Всего строк: ${escapeHtml(preview.total_rows)}</div>`;
  return `
    ${note}
    <div class="table-wrap artifact-table">
      <table>
        <thead><tr>${headers.map((value) => `<th>${escapeHtml(value)}</th>`).join("")}</tr></thead>
        <tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`).join("")}</tbody>
      </table>
    </div>
  `;
}

function renderMarkdown(text) {
  const lines = String(text || "").split("\n");
  const html = [];
  let inList = false;
  let inCode = false;
  const codeBuffer = [];

  function closeList() {
    if (inList) {
      html.push("</ul>");
      inList = false;
    }
  }

  function closeCode() {
    if (inCode) {
      html.push(`<pre class="artifact-code"><code>${escapeHtml(codeBuffer.join("\n"))}</code></pre>`);
      codeBuffer.length = 0;
      inCode = false;
    }
  }

  for (const line of lines) {
    if (line.startsWith("```")) {
      closeList();
      if (inCode) {
        closeCode();
      } else {
        inCode = true;
      }
      continue;
    }
    if (inCode) {
      codeBuffer.push(line);
      continue;
    }
    if (!line.trim()) {
      closeList();
      continue;
    }
    if (line.startsWith("# ")) {
      closeList();
      html.push(`<h3>${escapeHtml(line.slice(2))}</h3>`);
      continue;
    }
    if (line.startsWith("## ")) {
      closeList();
      html.push(`<h4>${escapeHtml(line.slice(3))}</h4>`);
      continue;
    }
    if (line.startsWith("### ")) {
      closeList();
      html.push(`<h5>${escapeHtml(line.slice(4))}</h5>`);
      continue;
    }
    if (line.startsWith("- ")) {
      if (!inList) {
        html.push('<ul class="artifact-markdown-list">');
        inList = true;
      }
      html.push(`<li>${escapeHtml(line.slice(2))}</li>`);
      continue;
    }
    closeList();
    html.push(`<p>${escapeHtml(line)}</p>`);
  }

  closeList();
  closeCode();
  return html.join("");
}

function renderArtifactPreviewPayload(payload) {
  if (!payload || payload.error) {
    dom.artifactPreview.innerHTML = `<div class="artifact-empty artifact-empty-compact">${escapeHtml(payload?.error || "Не удалось загрузить preview.")}</div>`;
    return;
  }

  renderArtifactChrome(payload.artifact);
  const preview = payload.preview || {};
  if (preview.kind === "table") {
    dom.artifactPreview.innerHTML = renderPreviewTable(preview);
    return;
  }
  if (preview.kind === "html") {
    dom.artifactPreview.innerHTML = `
      <div class="preview-note">HTML открыт во встроенном iframe.</div>
      <iframe class="artifact-frame" src="${escapeHtml(preview.url)}" title="${escapeHtml(payload.artifact.name)}"></iframe>
    `;
    return;
  }
  if (preview.kind === "markdown") {
    dom.artifactPreview.innerHTML = `
      ${preview.truncated ? `<div class="preview-note">Показан только фрагмент Markdown-файла.</div>` : ""}
      <div class="artifact-markdown">${renderMarkdown(preview.text)}</div>
    `;
    return;
  }
  if (preview.kind === "json" || preview.kind === "text") {
    dom.artifactPreview.innerHTML = `
      ${preview.truncated ? `<div class="preview-note">Показан только фрагмент файла: ${escapeHtml(preview.line_count)} строк.</div>` : ""}
      <pre class="artifact-code"><code>${escapeHtml(preview.text)}</code></pre>
    `;
    return;
  }
  dom.artifactPreview.innerHTML = `<div class="artifact-empty artifact-empty-compact">Для этого формата доступно только скачивание файла.</div>`;
}

function renderArtifactLoading(artifact) {
  renderArtifactChrome(artifact);
  dom.artifactPreview.innerHTML = `<div class="artifact-empty artifact-empty-compact">Загружаю preview…</div>`;
}

async function loadArtifactPreview(relativePath) {
  const artifact = findArtifact(relativePath);
  renderArtifactLoading(artifact);
  if (state.artifactPreviews.has(relativePath)) {
    renderArtifactPreviewPayload(state.artifactPreviews.get(relativePath));
    return;
  }

  state.loadingArtifactPath = relativePath;
  try {
    const response = await fetch(`/api/artifact?path=${encodeURIComponent(relativePath)}`, { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || `HTTP ${response.status}`);
    state.artifactPreviews.set(relativePath, payload);
    if (state.selectedArtifactPath === relativePath) {
      renderArtifactPreviewPayload(payload);
    }
  } catch (error) {
    if (state.selectedArtifactPath === relativePath) {
      renderArtifactChrome(artifact);
      dom.artifactPreview.innerHTML = `<div class="artifact-empty artifact-empty-compact">Не удалось загрузить preview: ${escapeHtml(error.message)}</div>`;
    }
  } finally {
    if (state.loadingArtifactPath === relativePath) {
      state.loadingArtifactPath = null;
    }
  }
}

function selectArtifact(relativePath) {
  state.selectedArtifactPath = relativePath;
  renderArtifacts(state.data?.artifacts || { summary: {}, items: [] });
}

function selectPrimaryExport(relativePath, { scrollIntoView = false } = {}) {
  state.selectedExportPath = relativePath;
  renderExportStudio(getCurrentPrimaryExports(), state.data || {});
  if (scrollIntoView) {
    dom.exportStudio?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function renderArtifacts(artifacts) {
  const summary = artifacts.summary || {};
  const allItems = artifacts.items || [];
  const filteredItems = getFilteredArtifacts(allItems);
  renderArtifactSummary(summary);
  renderArtifactFilters(summary);
  renderArtifactList(filteredItems);

  if (!allItems.length) {
    renderArtifactEmpty("Артефактов пока нет. Сначала запусти экспорт статистики.");
    return;
  }
  if (!filteredItems.length) {
    renderArtifactEmpty("По текущему фильтру артефактов ничего не найдено.");
    return;
  }

  const selectedVisible = filteredItems.some((item) => item.relative_path === state.selectedArtifactPath);
  if (!selectedVisible) {
    state.selectedArtifactPath = filteredItems[0].relative_path;
  }
  if (state.loadingArtifactPath === state.selectedArtifactPath) {
    renderArtifactLoading(findArtifact(state.selectedArtifactPath));
    return;
  }
  const cached = state.artifactPreviews.get(state.selectedArtifactPath);
  if (cached) {
    renderArtifactPreviewPayload(cached);
    return;
  }
  loadArtifactPreview(state.selectedArtifactPath);
}

function render(data) {
  const metrics = data.snapshot.metrics || {};
  const sqliteStats = data.snapshot.sqlite_stats || {};
  const primaryExports = getPrimaryExports(data.downloads || []);
  const logSignals = analyzeLogs(data.logs || {});
  const alerts = buildAlerts(data, logSignals);
  const health = buildHealthSummary(data, alerts, logSignals);

  dom.searchChip.textContent = `Поиск: ${data.config.search || "—"}`;
  dom.snapshotUpdatedAt.textContent = `Snapshot: ${metrics.generated_at_human || "ещё не создан"}`;

  renderHealth(health, data);
  renderAlerts(alerts);
  renderTaskCards(data.jobs.by_task, data.launchd);
  renderJobMonitor(data.jobs, data.launchd);
  renderPipeline(data);
  renderMainNegotiations(data);
  renderErrorList(logSignals);
  renderDownloads(primaryExports);
  renderLogs(data.logs, logSignals);
  renderExportStudio(primaryExports, data);
  renderArtifacts(data.artifacts || { summary: {}, items: [] });
  renderEmployers(metrics.top_employers || []);

  renderTableRows(dom.skippedTable, (sqliteStats.recent_skipped || []).slice(0, 10), [
    (row) => escapeHtml(formatDate(row.created_at)),
    (row) => escapeHtml(row.employer_name || "—"),
    (row) => row.alternate_url
      ? `<a class="vacancy-link" href="${escapeHtml(row.alternate_url)}" target="_blank" rel="noreferrer">${escapeHtml(row.name || "—")}</a>`
      : escapeHtml(row.name || "—"),
    (row) => `<span class="state-badge">${escapeHtml(row.reason || "—")}</span>`,
  ]);

  renderTableRows(dom.contactsTable, (sqliteStats.recent_contacts || []).slice(0, 10), [
    (row) => escapeHtml(formatDate(row.updated_at)),
    (row) => escapeHtml(row.employer_name || "—"),
    (row) => escapeHtml(row.vacancy_name || "—"),
    (row) => escapeHtml(row.email || "no email"),
  ]);

  const tone = health.tone === "danger"
    ? "danger"
    : health.tone === "warning"
      ? "warning"
      : health.tone === "info"
        ? "info"
        : "ok";
  setStatus(`Status: ${health.status} · snapshot ${health.snapshotAge}`, tone);
}

async function fetchOverview() {
  if (state.refreshing) return;
  state.refreshing = true;
  dom.refreshButton.disabled = true;
  setStatus("Обновляю данные…", "info");
  try {
    const response = await fetch("/api/overview", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    state.data = data;
    state.artifactPreviews.clear();
    render(data);
  } catch (error) {
    setStatus(`Не удалось обновить UI: ${error.message}`, "danger");
  } finally {
    state.refreshing = false;
    dom.refreshButton.disabled = false;
  }
}

async function runTask(task) {
  setStatus(`Запускаю ${task}…`, "info");
  try {
    const response = await fetch(`/api/run/${encodeURIComponent(task)}`, { method: "POST" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || `HTTP ${response.status}`);
    setStatus(`${payload.record.label}: задача поставлена на выполнение`, "info");
    await fetchOverview();
  } catch (error) {
    setStatus(`Не удалось запустить ${task}: ${error.message}`, "danger");
  }
}

dom.refreshButton.addEventListener("click", fetchOverview);
dom.artifactSearch.addEventListener("input", (event) => {
  state.artifactQuery = event.target.value;
  renderArtifacts(state.data?.artifacts || { summary: {}, items: [] });
});
dom.downloadList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-export-select]");
  if (!button) return;
  selectPrimaryExport(button.dataset.exportSelect, { scrollIntoView: true });
});
dom.exportNav.addEventListener("click", (event) => {
  const button = event.target.closest("[data-export-select]");
  if (!button) return;
  selectPrimaryExport(button.dataset.exportSelect);
});
dom.negotiationControls.addEventListener("click", (event) => {
  const button = event.target.closest("[data-negotiation-state]");
  if (!button) return;
  state.negotiationStateFilter = button.dataset.negotiationState;
  renderMainNegotiations(state.data || {});
});
dom.negotiationControls.addEventListener("input", (event) => {
  const target = event.target;
  if (!target.matches("[data-negotiation-query]")) return;
  state.negotiationQuery = target.value;
  renderMainNegotiations(state.data || {});
});
dom.exportStage.addEventListener("click", (event) => {
  const button = event.target.closest("[data-negotiation-state]");
  if (!button) return;
  state.negotiationStateFilter = button.dataset.negotiationState;
  renderExportStudio(getCurrentPrimaryExports(), state.data || {});
});
dom.exportStage.addEventListener("input", (event) => {
  const target = event.target;
  if (!target.matches("[data-negotiation-query]")) return;
  state.negotiationQuery = target.value;
  renderExportStudio(getCurrentPrimaryExports(), state.data || {});
});
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-log-toggle]");
  if (!button || !state.data) return;
  const key = button.dataset.logToggle;
  state.logFilters[key] = state.logFilters[key] === "all" ? "errors" : "all";
  button.textContent = state.logFilters[key] === "all" ? "errors only" : "show all";
  renderLogs(state.data.logs || {}, analyzeLogs(state.data.logs || {}));
});

fetchOverview();
initParticles();
setInterval(fetchOverview, 15000);
