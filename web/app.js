// ============================================================================
// CẤU HÌNH PHÁT HÀNH — CHỈ CẦN ĐIỀN 4 BIẾN NÀY SAU KHI BUILD FILE .EXE
// ============================================================================
const DOWNLOAD_URL =
  "https://github.com/CaoDuy136/wallpaper/releases/download/v1.0.0/WallMotion-Setup-v1.0.0.exe";
const APP_VERSION = "v1.0.0";
const FILE_SIZE = "59.3 MB";
const SHA256_HASH =
  "f78a3e5860c8a5f9d95a6465ed5659a27d6cd423cab8188f49d91968830c66e2";

// (Tùy chọn) Điền "owner/repo" (VD: "tenban/wallmotion") để tự động gọi
// GitHub Releases API lấy link tải .exe mới nhất, phiên bản, dung lượng và lượt tải.
const GITHUB_REPO = "CaoDuy136/wallpaper";

// Đường dẫn GitHub mặc định (tự đồng bộ nếu bạn điền GITHUB_REPO ở trên)
const GITHUB_URL = GITHUB_REPO
  ? `https://github.com/${GITHUB_REPO}`
  : "https://github.com/CaoDuy136/wallpaper";
const RELEASES_URL = `${GITHUB_URL}/releases`;
const ISSUES_URL = `${GITHUB_URL}/issues`;

// Danh sách Lịch sử phiên bản (Changelog) — thêm bản mới lên đầu mảng
const RELEASES = [
  {
    version: APP_VERSION,
    date: "25/12/2026",
    latest: true,
    fileName: extractFileName(DOWNLOAD_URL) || `WallMotion-Setup-${APP_VERSION}.exe`,
    size: FILE_SIZE,
    downloadUrl: DOWNLOAD_URL,
    summary:
      "Phiên bản phát hành đầu tiên (Initial Release) với lõi WorkerW siêu nhẹ và tự động tối ưu FPS khi chơi game.",
    changes: [
      {
        tag: "Kiến trúc",
        tone: "sky",
        text: "Triển khai cơ chế gắn lớp nền WorkerW tham khảo Lively Wallpaper, tương thích Windows 10 (1903+) và Windows 11 24H2.",
      },
      {
        tag: "Mới",
        tone: "indigo",
        text: "Hỗ trợ kéo thả hình nền động định dạng MP4 (H.264/HEVC), WebM và GIF với giải mã phần cứng DXVA2.",
      },
      {
        tag: "Tối ưu",
        tone: "emerald",
        text: "Tự động phát hiện ứng dụng/game toàn màn hình để tạm dừng hình nền (đưa GPU/CPU về ~0%) và tự dừng khi chạy pin.",
      },
      {
        tag: "Tiện ích",
        tone: "violet",
        text: "Chạy ngầm gọn nhẹ ở System Tray (~28 MB RAM), hỗ trợ phím tắt nhanh và cấu hình đa màn hình.",
      },
    ],
  },
];

// ============================================================================
// TRẠNG THÁI ỨNG DỤNG & ĐỒNG BỘ CẤU HÌNH LÊN GIAO DIỆN
// ============================================================================
const appState = {
  version: APP_VERSION,
  fileSize: FILE_SIZE,
  downloadUrl: DOWNLOAD_URL,
  sha256: SHA256_HASH,
  fileName: extractFileName(DOWNLOAD_URL) || `WallMotion-Setup-${APP_VERSION}.exe`,
  totalDownloads: null,
};

function extractFileName(url) {
  if (!url || typeof url !== "string") return "";
  const cleanUrl = url.split("?")[0];
  const lastSegment = cleanUrl.substring(cleanUrl.lastIndexOf("/") + 1);
  return lastSegment || "";
}

function isPlaceholderDownload(url) {
  return !url || url.includes("your-username/wallmotion");
}

function formatBytesToMB(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return FILE_SIZE;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function applyConfigToDOM() {
  document.querySelectorAll("[data-app-version]").forEach((el) => {
    el.textContent = appState.version;
  });

  document.querySelectorAll("[data-file-size]").forEach((el) => {
    el.textContent = appState.fileSize;
  });

  document.querySelectorAll("[data-file-name]").forEach((el) => {
    el.textContent = appState.fileName;
  });

  document.querySelectorAll("[data-download-link]").forEach((el) => {
    el.setAttribute("href", appState.downloadUrl);
    if (!isPlaceholderDownload(appState.downloadUrl)) {
      el.setAttribute("download", appState.fileName);
    } else {
      el.removeAttribute("download");
    }
  });

  document.querySelectorAll("[data-github-link]").forEach((el) => {
    el.setAttribute("href", GITHUB_URL);
  });

  document.querySelectorAll("[data-releases-link]").forEach((el) => {
    el.setAttribute("href", RELEASES_URL);
  });

  document.querySelectorAll("[data-issues-link]").forEach((el) => {
    el.setAttribute("href", ISSUES_URL);
  });

  const shaEl = document.getElementById("sha256Display");
  if (shaEl) shaEl.textContent = appState.sha256;

  const psCmdEl = document.getElementById("psVerifyCmd");
  if (psCmdEl) {
    psCmdEl.textContent = `Get-FileHash -Algorithm SHA256 .\\${appState.fileName}`;
  }

  const countBadge = document.getElementById("downloadCountBadge");
  if (countBadge && appState.totalDownloads !== null) {
    countBadge.textContent = `${appState.totalDownloads.toLocaleString("vi-VN")} lượt tải`;
    countBadge.classList.remove("hidden");
    countBadge.classList.add("inline-flex");
  }

  const yearEl = document.getElementById("currentYear");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }
}

// ============================================================================
// TỰ ĐỘNG ĐỒNG BỘ GITHUB RELEASES (KHI NGƯỜI DÙNG ĐIỀN GITHUB_REPO)
// ============================================================================
async function syncFromGitHubReleases() {
  if (!GITHUB_REPO || !GITHUB_REPO.includes("/")) return;

  try {
    const response = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/releases/latest`,
      { headers: { Accept: "application/vnd.github+json" } }
    );
    if (!response.ok) return;

    const release = await response.json();
    const assets = Array.isArray(release.assets) ? release.assets : [];
    const installer =
      assets.find((a) => /\.(exe|msi)$/i.test(a.name || "")) || assets[0];

    if (release.tag_name) {
      appState.version = release.tag_name;
    }
    if (installer) {
      if (installer.browser_download_url) {
        appState.downloadUrl = installer.browser_download_url;
      }
      if (installer.name) {
        appState.fileName = installer.name;
      }
      if (installer.size) {
        appState.fileSize = formatBytesToMB(installer.size);
      }
    }

    const totalDownloads = assets.reduce(
      (sum, asset) => sum + (Number(asset.download_count) || 0),
      0
    );
    if (totalDownloads > 0) {
      appState.totalDownloads = totalDownloads;
    }

    // Cập nhật bản mới nhất trong danh sách Changelog
    if (RELEASES.length > 0) {
      RELEASES[0].version = appState.version;
      RELEASES[0].fileName = appState.fileName;
      RELEASES[0].size = appState.fileSize;
      RELEASES[0].downloadUrl = appState.downloadUrl;
      if (release.published_at) {
        const dt = new Date(release.published_at);
        if (!Number.isNaN(dt.getTime())) {
          RELEASES[0].date = dt.toLocaleDateString("vi-VN");
        }
      }
    }

    applyConfigToDOM();
    renderChangelog();
  } catch {
    // Im lặng dùng cấu hình tĩnh dự phòng nếu ngoại tuyến hoặc chạm rate limit
  }
}

// ============================================================================
// RENDER CHANGELOG / LỊCH SỬ PHIÊN BẢN
// ============================================================================
function getTagClasses(tone) {
  switch (tone) {
    case "sky":
      return "border-sky-400/30 bg-sky-500/15 text-sky-300";
    case "emerald":
      return "border-emerald-400/30 bg-emerald-500/15 text-emerald-300";
    case "violet":
      return "border-violet-400/30 bg-violet-500/15 text-violet-300";
    default:
      return "border-indigo-400/30 bg-indigo-500/15 text-indigo-300";
  }
}

function renderChangelog() {
  const container = document.getElementById("changelogList");
  if (!container) return;

  container.innerHTML = RELEASES.map((rel) => {
    const latestBadge = rel.latest
      ? `<span class="rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">Mới nhất</span>`
      : "";

    const itemsHtml = rel.changes
      .map(
        (item) => `
          <li class="flex items-start gap-3 text-sm leading-relaxed text-slate-300">
            <span class="mt-0.5 inline-flex shrink-0 rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold ${getTagClasses(
              item.tone
            )}">${escapeHtml(item.tag)}</span>
            <span>${escapeHtml(item.text)}</span>
          </li>
        `
      )
      .join("");

    return `
      <article class="glass-card rounded-2xl p-6 sm:p-7">
        <div class="flex flex-col justify-between gap-4 border-b border-white/10 pb-5 sm:flex-row sm:items-center">
          <div>
            <div class="flex flex-wrap items-center gap-2.5">
              <h3 class="font-mono text-xl font-extrabold text-white">${escapeHtml(rel.version)}</h3>
              ${latestBadge}
              <span class="font-mono text-xs text-slate-400">Phát hành: ${escapeHtml(rel.date)}</span>
            </div>
            <p class="mt-2 text-sm text-slate-400">${escapeHtml(rel.summary)}</p>
          </div>
          <a
            data-download-link
            href="${escapeHtml(rel.downloadUrl)}"
            class="btn-neon inline-flex shrink-0 items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-semibold text-white"
          >
            <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 4v12m0 0l-4-4m4 4l4-4M4 19h16" />
            </svg>
            <span>Tải ${escapeHtml(rel.version)} (${escapeHtml(rel.size)})</span>
          </a>
        </div>
        <ul class="mt-5 space-y-3">
          ${itemsHtml}
        </ul>
      </article>
    `;
  }).join("");

  bindDownloadClickHandlers();
}

// ============================================================================
// TOAST NOTIFICATION & CLIPBOARD HELPER
// ============================================================================
let toastTimer = null;

function showToast(message, isWarning = false) {
  const toast = document.getElementById("toast");
  const msgEl = document.getElementById("toastMessage");
  const iconEl = document.getElementById("toastIcon");
  if (!toast || !msgEl) return;

  msgEl.textContent = message;
  if (iconEl) {
    iconEl.className = isWarning
      ? "flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-amber-500/20 text-amber-300"
      : "flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-emerald-500/20 text-emerald-400";
  }

  toast.classList.add("show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.classList.remove("show");
  }, 3200);
}

async function copyToClipboard(text, successMsg) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const temp = document.createElement("textarea");
      temp.value = text;
      temp.setAttribute("readonly", "");
      temp.style.position = "fixed";
      temp.style.left = "-9999px";
      document.body.appendChild(temp);
      temp.select();
      document.execCommand("copy");
      document.body.removeChild(temp);
    }
    showToast(successMsg);
    return true;
  } catch {
    showToast("Không thể sao chép tự động, vui lòng bôi đen và copy thủ công.", true);
    return false;
  }
}

// ============================================================================
// PHÁT HIỆN THIẾT BỊ DI ĐỘNG / KHÔNG PHẢI WINDOWS
// ============================================================================
function initPlatformDetection() {
  const banner = document.getElementById("mobileNoticeBanner");
  const textEl = document.getElementById("mobileNoticeText");
  const shareBtn = document.getElementById("btnShareToPc");
  const dismissBtn = document.getElementById("btnDismissMobileNotice");
  if (!banner) return;

  const ua = navigator.userAgent || "";
  const isMobileUA = /Android|iPhone|iPad|iPod|Mobile|Opera Mini|IEMobile/i.test(ua);
  const isSmallScreen = window.innerWidth < 768;
  const isWindows = /Windows|Win32|Win64|WOW64/i.test(ua);

  if (isMobileUA || isSmallScreen) {
    banner.classList.remove("hidden");
  } else if (!isWindows && textEl) {
    textEl.innerHTML =
      'Bạn đang truy cập từ hệ điều hành khác — <strong class="font-semibold text-white">WallMotion (.exe)</strong> được thiết kế riêng cho <strong class="font-semibold text-white">Windows 10/11 64-bit</strong>.';
    banner.classList.remove("hidden");
  }

  if (shareBtn) {
    shareBtn.addEventListener("click", async () => {
      const pageUrl = window.location.href;
      if (navigator.share && isMobileUA) {
        try {
          await navigator.share({
            title: `WallMotion ${appState.version} — Hình nền động Windows`,
            text: "Mở link này trên PC Windows 10/11 để tải WallMotion (.exe):",
            url: pageUrl,
          });
          return;
        } catch {
          // Nếu người dùng hủy share sheet thì fallback copy link
        }
      }
      await copyToClipboard(
        pageUrl,
        "Đã sao chép link trang web — hãy gửi sang PC Windows để tải file .exe!"
      );
    });
  }

  if (dismissBtn) {
    dismissBtn.addEventListener("click", () => {
      banner.classList.add("hidden");
    });
  }
}

// ============================================================================
// XỬ LÝ NÚT TẢI XUỐNG & MODAL NHẮC CẤU HÌNH LINK THẬT
// ============================================================================
function openSetupModal() {
  const modal = document.getElementById("setupModal");
  if (modal) modal.classList.remove("hidden");
}

function closeSetupModal() {
  const modal = document.getElementById("setupModal");
  if (modal) modal.classList.add("hidden");
}

function bindDownloadClickHandlers() {
  document.querySelectorAll("[data-download-link]").forEach((link) => {
    if (link.dataset.boundDownload === "true") return;
    link.dataset.boundDownload = "true";

    link.addEventListener("click", (event) => {
      const href = link.getAttribute("href") || appState.downloadUrl;
      if (isPlaceholderDownload(href)) {
        event.preventDefault();
        openSetupModal();
        return;
      }

      const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || "");
      if (isMobile) {
        showToast(
          "Đang tải file .exe — hãy chuyển tệp sang PC Windows 10/11 để cài đặt!",
          true
        );
      } else {
        showToast(`Đang bắt đầu tải ${appState.fileName}...`);
      }
    });
  });
}

// ============================================================================
// LIVE WINDOWS 11 WALLPAPER ENGINE MOCKUP (HTML5 CANVAS 60 FPS)
// ============================================================================
const WALLPAPER_PRESETS = {
  nebula: {
    title: "Nebula Flow",
    meta: "MP4 · 4K 60fps",
    gpu: "1.6%",
  },
  cyberrain: {
    title: "Cyber Rain",
    meta: "WebM · 1440p 60fps",
    gpu: "1.4%",
  },
  orbital: {
    title: "Orbital Rings",
    meta: "MP4 · 4K 60fps",
    gpu: "1.9%",
  },
  synthwave: {
    title: "Horizon Pulse",
    meta: "GIF · 1080p Loop",
    gpu: "1.1%",
  },
};

function initInteractiveDesktopMockup() {
  const canvas = document.getElementById("wallpaperCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const presetKeys = Object.keys(WALLPAPER_PRESETS);
  let activePreset = "nebula";
  let isManuallyPaused = false;
  let isGameMode = false;
  let isCanvasInView = true;
  let animTime = 0;
  let lastFrameTs = performance.now();

  const prefersReducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;

  // Pre-seed stars & rain streaks for deterministic smoothness
  const stars = Array.from({ length: 65 }, (_, i) => ({
    x: ((i * 73) % 100) / 100,
    y: ((i * 41) % 100) / 100,
    r: 0.7 + (i % 4) * 0.45,
    speed: 0.25 + (i % 5) * 0.14,
    phase: i * 0.8,
  }));

  const raindrops = Array.from({ length: 52 }, (_, i) => ({
    x: ((i * 37) % 100) / 100,
    y: ((i * 59) % 100) / 100,
    len: 26 + (i % 6) * 14,
    speed: 0.22 + (i % 5) * 0.08,
    hue: i % 3 === 0 ? "#A855F7" : i % 2 === 0 ? "#38BDF8" : "#6366F1",
  }));

  function resizeCanvas() {
    const parent = canvas.parentElement;
    if (!parent) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.75);
    const width = Math.max(parent.clientWidth, 320);
    const height = Math.max(parent.clientHeight, 320);
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawNebula(w, h, t) {
    const bg = ctx.createLinearGradient(0, 0, w, h);
    bg.addColorStop(0, "#070B16");
    bg.addColorStop(0.5, "#0D152C");
    bg.addColorStop(1, "#140E29");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    // 3 flowing aurora blobs
    const orbs = [
      {
        x: w * (0.28 + Math.sin(t * 0.45) * 0.14),
        y: h * (0.35 + Math.cos(t * 0.35) * 0.12),
        r: Math.max(w, h) * 0.45,
        c1: "rgba(56, 189, 248, 0.38)",
        c2: "rgba(37, 99, 235, 0.0)",
      },
      {
        x: w * (0.72 + Math.cos(t * 0.38) * 0.13),
        y: h * (0.42 + Math.sin(t * 0.5) * 0.14),
        r: Math.max(w, h) * 0.48,
        c1: "rgba(139, 92, 246, 0.36)",
        c2: "rgba(139, 92, 246, 0.0)",
      },
      {
        x: w * (0.5 + Math.sin(t * 0.25 + 1.5) * 0.18),
        y: h * (0.72 + Math.cos(t * 0.32) * 0.1),
        r: Math.max(w, h) * 0.4,
        c1: "rgba(99, 102, 241, 0.32)",
        c2: "rgba(99, 102, 241, 0.0)",
      },
    ];

    orbs.forEach((orb) => {
      const grad = ctx.createRadialGradient(orb.x, orb.y, 0, orb.x, orb.y, orb.r);
      grad.addColorStop(0, orb.c1);
      grad.addColorStop(1, orb.c2);
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);
    });

    // Flowing light ribbons
    for (let wave = 0; wave < 3; wave++) {
      ctx.beginPath();
      const baseY = h * (0.38 + wave * 0.14);
      for (let x = 0; x <= w; x += 24) {
        const y =
          baseY +
          Math.sin(x * 0.0055 + t * (0.85 + wave * 0.22) + wave * 1.4) * 32 +
          Math.cos(x * 0.003 - t * 0.5) * 18;
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle =
        wave === 0
          ? "rgba(56, 189, 248, 0.22)"
          : wave === 1
          ? "rgba(129, 140, 248, 0.2)"
          : "rgba(192, 132, 252, 0.18)";
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // Subtle drifting stars
    stars.forEach((s) => {
      const sx = ((s.x + t * 0.006 * s.speed) % 1) * w;
      const sy = s.y * h;
      const alpha = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 2 + s.phase));
      ctx.fillStyle = `rgba(224, 242, 254, ${alpha.toFixed(2)})`;
      ctx.beginPath();
      ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
      ctx.fill();
    });
  }

  function drawCyberRain(w, h, t) {
    const bg = ctx.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, "#050A14");
    bg.addColorStop(0.55, "#0B192E");
    bg.addColorStop(1, "#161130");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    // Ambient city bokeh glow
    const glow = ctx.createRadialGradient(w * 0.25, h * 0.8, 10, w * 0.25, h * 0.8, w * 0.55);
    glow.addColorStop(0, "rgba(34, 211, 238, 0.28)");
    glow.addColorStop(1, "rgba(34, 211, 238, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, w, h);

    const glow2 = ctx.createRadialGradient(w * 0.8, h * 0.25, 10, w * 0.8, h * 0.25, w * 0.45);
    glow2.addColorStop(0, "rgba(168, 85, 247, 0.25)");
    glow2.addColorStop(1, "rgba(168, 85, 247, 0)");
    ctx.fillStyle = glow2;
    ctx.fillRect(0, 0, w, h);

    // Rain streaks
    ctx.lineCap = "round";
    raindrops.forEach((drop) => {
      const x = drop.x * w;
      const y = ((drop.y + t * drop.speed) % 1.2) * h - drop.len;
      const grad = ctx.createLinearGradient(x, y, x, y + drop.len);
      grad.addColorStop(0, "rgba(56, 189, 248, 0)");
      grad.addColorStop(1, drop.hue);
      ctx.strokeStyle = grad;
      ctx.lineWidth = 1.6;
      ctx.globalAlpha = 0.72;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x - 4, y + drop.len);
      ctx.stroke();
    });
    ctx.globalAlpha = 1;
  }

  function drawOrbital(w, h, t) {
    const bg = ctx.createRadialGradient(w * 0.5, h * 0.48, 10, w * 0.5, h * 0.48, Math.max(w, h) * 0.7);
    bg.addColorStop(0, "#1A1440");
    bg.addColorStop(0.55, "#0B1022");
    bg.addColorStop(1, "#060913");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, w, h);

    const cx = w * 0.5;
    const cy = h * 0.48;
    const maxR = Math.min(w, h) * 0.44;

    // Core glow
    const core = ctx.createRadialGradient(cx, cy, 4, cx, cy, maxR * 0.45);
    core.addColorStop(0, "rgba(192, 132, 252, 0.42)");
    core.addColorStop(0.5, "rgba(99, 102, 241, 0.18)");
    core.addColorStop(1, "rgba(99, 102, 241, 0)");
    ctx.fillStyle = core;
    ctx.fillRect(0, 0, w, h);

    // Tilted concentric orbital rings + glowing satellites
    for (let i = 1; i <= 5; i++) {
      const rx = maxR * (0.28 + i * 0.16);
      const ry = rx * (0.42 + Math.sin(t * 0.4 + i) * 0.08);
      const rot = t * 0.18 * (i % 2 === 0 ? 1 : -1) + i * 0.45;

      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(rot);
      ctx.beginPath();
      ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
      ctx.strokeStyle =
        i % 2 === 0 ? "rgba(56, 189, 248, 0.34)" : "rgba(167, 139, 250, 0.32)";
      ctx.lineWidth = 1.4;
      ctx.stroke();

      // Orbiting satellite particle
      const angle = t * (0.65 + i * 0.18) + i * 2;
      const px = Math.cos(angle) * rx;
      const py = Math.sin(angle) * ry;
      ctx.fillStyle = i % 2 === 0 ? "#38BDF8" : "#E879F9";
      ctx.beginPath();
      ctx.arc(px, py, 3.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  function drawSynthwave(w, h, t) {
    const horizon = h * 0.56;
    const sky = ctx.createLinearGradient(0, 0, 0, horizon);
    sky.addColorStop(0, "#09081A");
    sky.addColorStop(0.6, "#24114A");
    sky.addColorStop(1, "#5B21B6");
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, w, horizon);

    // Twinkling stars in upper sky
    stars.forEach((s) => {
      if (s.y > 0.54) return;
      const alpha = 0.25 + 0.65 * (0.5 + 0.5 * Math.sin(t * 2.3 + s.phase));
      ctx.fillStyle = `rgba(248, 250, 252, ${alpha.toFixed(2)})`;
      ctx.beginPath();
      ctx.arc(s.x * w, s.y * h, s.r, 0, Math.PI * 2);
      ctx.fill();
    });

    // Neon Sun on Horizon
    const sunR = Math.min(w, h) * 0.19;
    const sunY = horizon - sunR * 0.32;
    const sunGrad = ctx.createLinearGradient(0, sunY - sunR, 0, sunY + sunR);
    sunGrad.addColorStop(0, "#FDE047");
    sunGrad.addColorStop(0.5, "#EC4899");
    sunGrad.addColorStop(1, "#7C3AED");
    ctx.save();
    ctx.beginPath();
    ctx.arc(w * 0.5, sunY, sunR, 0, Math.PI * 2);
    ctx.fillStyle = sunGrad;
    ctx.fill();
    ctx.restore();

    // Ground Plane
    const ground = ctx.createLinearGradient(0, horizon, 0, h);
    ground.addColorStop(0, "#1E103A");
    ground.addColorStop(1, "#070B16");
    ctx.fillStyle = ground;
    ctx.fillRect(0, horizon, w, h - horizon);

    // Perspective Grid Lines
    ctx.strokeStyle = "rgba(56, 189, 248, 0.34)";
    ctx.lineWidth = 1;
    for (let i = -8; i <= 8; i++) {
      ctx.beginPath();
      ctx.moveTo(w * 0.5 + i * 24, horizon);
      ctx.lineTo(w * 0.5 + i * 115, h);
      ctx.stroke();
    }

    // Moving Horizontal Grid Lines
    for (let row = 0; row < 10; row++) {
      const progress = ((row / 10) + (t * 0.22) % 0.1) % 1;
      const y = horizon + Math.pow(progress, 1.85) * (h - horizon);
      ctx.strokeStyle = `rgba(192, 132, 252, ${(0.15 + progress * 0.35).toFixed(2)})`;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
  }

  function renderCurrentFrame() {
    const parent = canvas.parentElement;
    if (!parent) return;
    const w = parent.clientWidth;
    const h = parent.clientHeight;
    if (activePreset === "cyberrain") drawCyberRain(w, h, animTime);
    else if (activePreset === "orbital") drawOrbital(w, h, animTime);
    else if (activePreset === "synthwave") drawSynthwave(w, h, animTime);
    else drawNebula(w, h, animTime);
  }

  function loop(now) {
    const dt = Math.min((now - lastFrameTs) / 1000, 0.05);
    lastFrameTs = now;

    if (!isManuallyPaused && !isGameMode && isCanvasInView && !prefersReducedMotion) {
      animTime += dt;
      renderCurrentFrame();
    }

    requestAnimationFrame(loop);
  }

  // Sync UI state for presets, pause, and game-mode simulation
  function updateMockupTelemetry() {
    const presetInfo = WALLPAPER_PRESETS[activePreset];
    const titleEl = document.getElementById("activePresetTitle");
    const metaEl = document.getElementById("activePresetMeta");
    const perfText = document.getElementById("livePerfText");
    const perfDot = document.getElementById("livePerfDot");
    const perfPill = document.getElementById("livePerfPill");
    const gpuFill = document.getElementById("gpuMeterFill");
    const gpuLabel = document.getElementById("gpuMeterLabel");
    const pauseIcon = document.getElementById("mockPauseIcon");
    const pauseText = document.getElementById("mockPauseText");
    const gameOverlay = document.getElementById("gameModeOverlay");
    const simBtn = document.getElementById("btnSimGame");
    const simLabel = document.getElementById("btnSimGameLabel");

    if (titleEl) titleEl.textContent = presetInfo.title;
    if (metaEl) metaEl.textContent = presetInfo.meta;

    const paused = isManuallyPaused || isGameMode;

    if (pauseIcon) pauseIcon.textContent = isManuallyPaused ? "▶" : "⏸";
    if (pauseText) pauseText.textContent = isManuallyPaused ? "Tiếp tục" : "Tạm dừng";

    if (gameOverlay) {
      gameOverlay.classList.toggle("opacity-100", isGameMode);
      gameOverlay.classList.toggle("opacity-0", !isGameMode);
    }

    if (simBtn && simLabel) {
      simBtn.setAttribute("aria-pressed", String(isGameMode));
      simLabel.textContent = isGameMode
        ? "Thoát chế độ Chơi Game"
        : "Thử chế độ Chơi Game (Auto-Pause)";
      simBtn.classList.toggle("border-emerald-400/50", isGameMode);
      simBtn.classList.toggle("text-emerald-300", isGameMode);
    }

    if (perfText && perfDot && perfPill) {
      if (isGameMode) {
        perfText.textContent = "Tự tạm dừng (Game) · GPU 0.0%";
        perfDot.className = "h-1.5 w-1.5 rounded-full bg-amber-400";
        perfPill.className =
          "hidden items-center gap-2 rounded-full border border-amber-400/30 bg-amber-500/15 px-2.5 py-1 font-mono text-[10px] font-medium text-amber-200 sm:inline-flex";
      } else if (isManuallyPaused) {
        perfText.textContent = "Đã tạm dừng · GPU 0.0%";
        perfDot.className = "h-1.5 w-1.5 rounded-full bg-slate-400";
        perfPill.className =
          "hidden items-center gap-2 rounded-full border border-white/15 bg-white/10 px-2.5 py-1 font-mono text-[10px] font-medium text-slate-300 sm:inline-flex";
      } else {
        perfText.textContent = `Đang phát · 60 FPS · GPU ${presetInfo.gpu}`;
        perfDot.className = "h-1.5 w-1.5 rounded-full bg-emerald-400";
        perfPill.className =
          "hidden items-center gap-2 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2.5 py-1 font-mono text-[10px] font-medium text-emerald-300 sm:inline-flex";
      }
    }

    if (gpuFill && gpuLabel) {
      gpuFill.style.width = paused ? "2%" : "16%";
      gpuLabel.textContent = paused ? "0.0% GPU" : `${presetInfo.gpu} GPU`;
    }

    // Highlight active preset card
    document.querySelectorAll("#presetGrid [data-preset]").forEach((btn) => {
      const isCurrent = btn.dataset.preset === activePreset;
      btn.classList.toggle("is-active", isCurrent);
      const badge = btn.querySelector(".preset-active-badge");
      if (badge) badge.classList.toggle("hidden", !isCurrent);
    });
  }

  function selectPreset(presetId) {
    if (!WALLPAPER_PRESETS[presetId]) return;
    activePreset = presetId;
    if (isGameMode) isGameMode = false;
    updateMockupTelemetry();
    renderCurrentFrame();
  }

  // Bind preset click buttons
  document.querySelectorAll("#presetGrid [data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectPreset(btn.dataset.preset);
    });
  });

  // Bind Pause / Resume button
  const btnMockPause = document.getElementById("btnMockPause");
  if (btnMockPause) {
    btnMockPause.addEventListener("click", () => {
      isManuallyPaused = !isManuallyPaused;
      if (!isManuallyPaused && isGameMode) isGameMode = false;
      updateMockupTelemetry();
    });
  }

  // Bind Game Mode Auto-Pause Simulator button
  const btnSimGame = document.getElementById("btnSimGame");
  if (btnSimGame) {
    btnSimGame.addEventListener("click", () => {
      isGameMode = !isGameMode;
      updateMockupTelemetry();
    });
  }

  // Interactive Windows 11 System Tray Popover
  const trayTrigger = document.getElementById("btnTrayTrigger");
  const trayPopover = document.getElementById("trayPopover");
  const trayTogglePause = document.getElementById("trayTogglePause");
  const trayNext = document.getElementById("trayNextWallpaper");

  if (trayTrigger && trayPopover) {
    trayTrigger.addEventListener("click", (e) => {
      e.stopPropagation();
      trayPopover.classList.toggle("hidden");
    });
    document.addEventListener("click", (e) => {
      if (!trayPopover.contains(e.target) && !trayTrigger.contains(e.target)) {
        trayPopover.classList.add("hidden");
      }
    });
  }

  if (trayTogglePause) {
    trayTogglePause.addEventListener("click", () => {
      isManuallyPaused = !isManuallyPaused;
      isGameMode = false;
      updateMockupTelemetry();
      showToast(isManuallyPaused ? "Đã tạm dừng hình nền qua System Tray." : "Đã tiếp tục phát hình nền.");
    });
  }

  if (trayNext) {
    trayNext.addEventListener("click", () => {
      const idx = presetKeys.indexOf(activePreset);
      const nextKey = presetKeys[(idx + 1) % presetKeys.length];
      selectPreset(nextKey);
      showToast(`Đã chuyển sang hình nền: ${WALLPAPER_PRESETS[nextKey].title}`);
    });
  }

  // Pause canvas loop automatically when scrolled out of viewport
  if ("IntersectionObserver" in window) {
    const canvasObserver = new IntersectionObserver(
      (entries) => {
        isCanvasInView = Boolean(entries[0] && entries[0].isIntersecting);
      },
      { threshold: 0.05 }
    );
    canvasObserver.observe(canvas);
  }

  // Live Windows Taskbar Clock
  function updateWinClock() {
    const timeEl = document.getElementById("winClockTime");
    const dateEl = document.getElementById("winClockDate");
    const now = new Date();
    if (timeEl) {
      timeEl.textContent = now.toLocaleTimeString("vi-VN", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      });
    }
    if (dateEl) {
      dateEl.textContent = now.toLocaleDateString("vi-VN", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
      });
    }
  }

  resizeCanvas();
  updateMockupTelemetry();
  renderCurrentFrame();
  updateWinClock();
  setInterval(updateWinClock, 30000);
  window.addEventListener("resize", () => {
    resizeCanvas();
    renderCurrentFrame();
  });

  requestAnimationFrame(loop);
}

// ============================================================================
// HIỆU ỨNG UI: BENTO SPOTLIGHT, SCROLL REVEAL, NAVBAR, MOBILE MENU, COPY SHA
// ============================================================================
function initUIInteractions() {
  // Sticky navbar elevation on scroll
  const navbar = document.getElementById("navbar");
  if (navbar) {
    const onScroll = () => {
      navbar.classList.toggle("scrolled", window.scrollY > 18);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // Mobile Menu Drawer Toggle
  const menuBtn = document.getElementById("mobileMenuBtn");
  const mobileMenu = document.getElementById("mobileMenu");
  const iconOpen = document.getElementById("menuIconOpen");
  const iconClose = document.getElementById("menuIconClose");

  function setMobileMenu(open) {
    if (!menuBtn || !mobileMenu) return;
    menuBtn.setAttribute("aria-expanded", String(open));
    mobileMenu.classList.toggle("hidden", !open);
    if (iconOpen) iconOpen.classList.toggle("hidden", open);
    if (iconClose) iconClose.classList.toggle("hidden", !open);
  }

  if (menuBtn && mobileMenu) {
    menuBtn.addEventListener("click", () => {
      const isClosed = mobileMenu.classList.contains("hidden");
      setMobileMenu(isClosed);
    });

    document.querySelectorAll(".mobile-nav-link").forEach((link) => {
      link.addEventListener("click", () => setMobileMenu(false));
    });
  }

  // Copy SHA-256 Hash Button
  const btnCopySha = document.getElementById("btnCopySha");
  const copyShaLabel = document.getElementById("copyShaLabel");
  if (btnCopySha) {
    btnCopySha.addEventListener("click", async () => {
      const copied = await copyToClipboard(
        appState.sha256,
        "Đã sao chép mã kiểm tra SHA-256!"
      );
      if (copied && copyShaLabel) {
        copyShaLabel.textContent = "Đã sao chép ✓";
        setTimeout(() => {
          copyShaLabel.textContent = "Copy SHA-256";
        }, 2000);
      }
    });
  }

  // Copy PowerShell Verify Command
  const btnCopyPsCmd = document.getElementById("btnCopyPsCmd");
  if (btnCopyPsCmd) {
    btnCopyPsCmd.addEventListener("click", () => {
      const cmd = `Get-FileHash -Algorithm SHA256 .\\${appState.fileName}`;
      copyToClipboard(cmd, "Đã sao chép lệnh kiểm tra PowerShell!");
    });
  }

  // Setup Modal Close Controls
  const btnCloseModal = document.getElementById("btnCloseSetupModal");
  const btnCloseModalOk = document.getElementById("btnCloseSetupModalOk");
  const setupModal = document.getElementById("setupModal");
  if (btnCloseModal) btnCloseModal.addEventListener("click", closeSetupModal);
  if (btnCloseModalOk) btnCloseModalOk.addEventListener("click", closeSetupModal);
  if (setupModal) {
    setupModal.addEventListener("click", (e) => {
      if (e.target === setupModal) closeSetupModal();
    });
  }

  // Escape key closes overlays
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeSetupModal();
      setMobileMenu(false);
      const trayPopover = document.getElementById("trayPopover");
      if (trayPopover) trayPopover.classList.add("hidden");
    }
  });

  // Bento Card Cursor-Following Spotlight Glow
  document.querySelectorAll(".bento-card").forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--mouse-x", `${e.clientX - rect.left}px`);
      card.style.setProperty("--mouse-y", `${e.clientY - rect.top}px`);
    });
  });

  // Safe Progressive Scroll Reveal
  const prefersReducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)"
  ).matches;
  const revealNodes = document.querySelectorAll(".reveal");

  if (!prefersReducedMotion && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.remove("reveal-pending");
            entry.target.classList.add("is-visible");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.01, rootMargin: "90px 0px 90px 0px" }
    );

    revealNodes.forEach((el) => {
      const rect = el.getBoundingClientRect();
      if (rect.top > window.innerHeight * 0.92) {
        el.classList.add("reveal-pending");
        observer.observe(el);
      } else {
        el.classList.add("is-visible");
      }
    });
  }
}

// ============================================================================
// KHỞI CHẠY TRANG
// ============================================================================
document.addEventListener("DOMContentLoaded", () => {
  applyConfigToDOM();
  renderChangelog();
  bindDownloadClickHandlers();
  initPlatformDetection();
  initUIInteractions();
  initInteractiveDesktopMockup();
  syncFromGitHubReleases();
});
