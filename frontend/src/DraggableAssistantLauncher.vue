<script lang="ts">
export type LauncherPoint = { x: number; y: number };
export type LauncherViewport = { left: number; top: number; width: number; height: number; margin: number };

/** Layout-viewport coordinates, including visualViewport offsets when zoomed. */
export function clampLauncherPoint(point: LauncherPoint, view: LauncherViewport, size: LauncherPoint): LauncherPoint {
  const minX = view.left + Math.min(view.margin, Math.max(0, (view.width - size.x) / 2));
  const minY = view.top + Math.min(view.margin, Math.max(0, (view.height - size.y) / 2));
  const maxX = Math.max(minX, view.left + view.width - size.x - view.margin);
  const maxY = Math.max(minY, view.top + view.height - size.y - view.margin);
  return {
    x: Math.min(maxX, Math.max(minX, Number.isFinite(point.x) ? point.x : maxX)),
    y: Math.min(maxY, Math.max(minY, Number.isFinite(point.y) ? point.y : maxY)),
  };
}
</script>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';

const props = defineProps<{ expanded: boolean }>();
const emit = defineEmits<{ toggle: [] }>();
const STORAGE_KEY = 'dentalguard.assistant-position.v1';
const launcher = ref<HTMLButtonElement>();
const ready = ref(false), dragging = ref(false), moveMenu = ref(false);
const point = ref<LauncherPoint>({ x: 0, y: 0 });
const relative = ref<LauncherPoint>({ x: 1, y: 1 });
const view = ref<LauncherViewport>({ left: 0, top: 0, width: 0, height: 0, margin: 24 });
const size = ref<LauncherPoint>({ x: 72, y: 72 });
let pointer: { id: number; x: number; y: number; origin: LauncherPoint } | undefined;
let suppressClickUntil = 0;
let resizeFrame = 0;
let disposed = false;
let observedViewport: VisualViewport | null = null;
let resizeObserver: ResizeObserver | undefined;

const locationStyle = computed(() => ({ left: `${point.value.x}px`, top: `${point.value.y}px` }));
const positionButtonStyle = computed(() => {
  const above = point.value.y - 48;
  const y = above >= view.value.top + view.value.margin ? above : point.value.y + size.value.y + 8;
  const pos = clampLauncherPoint({ x: point.value.x, y }, view.value, { x: 72, y: 44 });
  return { left: `${pos.x}px`, top: `${pos.y}px` };
});
const menuStyle = computed(() => {
  const before = point.value.x - 192;
  const width = Math.min(184, Math.max(0, view.value.width - 2 * view.value.margin));
  const height = Math.min(236, Math.max(44, view.value.height - 2 * view.value.margin));
  const pos = clampLauncherPoint({ x: before >= view.value.left + view.value.margin ? before : point.value.x + size.value.x + 8, y: point.value.y - 190 }, view.value, { x: width, y: height });
  return { left: `${pos.x}px`, top: `${pos.y}px`, width: `${width}px`, maxHeight: `${height}px` };
});

function limits() {
  return {
    end: clampLauncherPoint({ x: Infinity, y: Infinity }, view.value, size.value),
  };
}

function remember() {
  // Store UI position only. No account, consultation or health information.
  const lower = clampLauncherPoint({ x: -Number.MAX_VALUE, y: -Number.MAX_VALUE }, view.value, size.value);
  const upper = limits().end;
  relative.value = {
    x: upper.x > lower.x ? (point.value.x - lower.x) / (upper.x - lower.x) : 1,
    y: upper.y > lower.y ? (point.value.y - lower.y) / (upper.y - lower.y) : 1,
  };
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(relative.value)); } catch { /* Private browsing may disable storage. */ }
}

function remeasure() {
  const vv = window.visualViewport;
  const safe = launcher.value ? getComputedStyle(launcher.value) : undefined;
  const insets = safe ? [safe.scrollMarginTop, safe.scrollMarginRight, safe.scrollMarginBottom, safe.scrollMarginLeft].map(value => Number.parseFloat(value) || 0) : [0];
  const margin = Math.max(window.innerWidth <= 620 ? 16 : 24, ...insets.map(value => value + 8));
  view.value = {
    left: vv?.offsetLeft ?? 0, top: vv?.offsetTop ?? 0,
    width: vv?.width ?? document.documentElement.clientWidth,
    height: vv?.height ?? window.innerHeight, margin,
  };
  if (launcher.value) size.value = { x: launcher.value.offsetWidth, y: launcher.value.offsetHeight };
  const lower = clampLauncherPoint({ x: -Number.MAX_VALUE, y: -Number.MAX_VALUE }, view.value, size.value);
  const upper = limits().end;
  point.value = clampLauncherPoint({ x: lower.x + relative.value.x * (upper.x - lower.x), y: lower.y + relative.value.y * (upper.y - lower.y) }, view.value, size.value);
}

function scheduleRemeasure() {
  if (disposed) return;
  if (!resizeFrame) resizeFrame = requestAnimationFrame(() => {
    resizeFrame = 0;
    if (pointer) stopDrag();
    remeasure();
  });
}

function startDrag(event: PointerEvent) {
  if (!event.isPrimary || event.button !== 0 || pointer) return;
  pointer = { id: event.pointerId, x: event.clientX, y: event.clientY, origin: { ...point.value } };
  dragging.value = false;
  suppressClickUntil = 0;
  try { launcher.value?.setPointerCapture(event.pointerId); } catch { /* Window listeners below are the fallback. */ }
}

function moveDrag(event: PointerEvent) {
  if (!pointer || pointer.id !== event.pointerId) return;
  const dx = event.clientX - pointer.x, dy = event.clientY - pointer.y;
  if (!dragging.value && Math.hypot(dx, dy) < 6) return;
  dragging.value = true;
  moveMenu.value = false;
  point.value = clampLauncherPoint({ x: pointer.origin.x + dx, y: pointer.origin.y + dy }, view.value, size.value);
  event.preventDefault();
}

function stopDrag(event?: PointerEvent) {
  if (!pointer || (event && event.pointerId !== pointer.id)) return;
  const id = pointer.id;
  pointer = undefined;
  if (dragging.value) {
    suppressClickUntil = Date.now() + 500;
    remember();
    if (event?.cancelable) event.preventDefault();
  }
  dragging.value = false;
  try { if (launcher.value?.hasPointerCapture(id)) launcher.value.releasePointerCapture(id); } catch { /* Capture may already be lost. */ }
}

function activate(event: MouseEvent) {
  // Native Enter/Space and assistive-technology clicks have detail=0 and remain usable.
  if (event.detail > 0 && Date.now() < suppressClickUntil) {
    event.preventDefault();
    event.stopPropagation();
    return;
  }
  emit('toggle');
}

function nudge(dx: number, dy: number) {
  point.value = clampLauncherPoint({ x: point.value.x + dx, y: point.value.y + dy }, view.value, size.value);
  remember();
}

function resetPosition() {
  relative.value = { x: 1, y: 1 };
  remeasure();
  remember();
}

function onKey(event: KeyboardEvent) {
  const steps: Record<string, LauncherPoint> = { ArrowLeft: { x: -16, y: 0 }, ArrowRight: { x: 16, y: 0 }, ArrowUp: { x: 0, y: -16 }, ArrowDown: { x: 0, y: 16 } };
  if (steps[event.key]) {
    event.preventDefault();
    nudge(steps[event.key].x, steps[event.key].y);
  } else if (event.key === 'Home') {
    event.preventDefault();
    resetPosition();
  } else if (event.key === 'Escape') {
    moveMenu.value = false;
  }
}

watch(() => props.expanded, value => { if (!value) moveMenu.value = false; });

onMounted(async () => {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
    if (saved && Number.isFinite(saved.x) && Number.isFinite(saved.y)) {
      relative.value = { x: Math.max(0, Math.min(1, saved.x)), y: Math.max(0, Math.min(1, saved.y)) };
    }
  } catch { /* An unavailable or old UI preference must not disable the launcher. */ }
  await nextTick();
  if (disposed) return;
  remeasure();
  ready.value = true;
  observedViewport = window.visualViewport;
  window.addEventListener('resize', scheduleRemeasure);
  window.addEventListener('pointermove', moveDrag, { passive: false });
  window.addEventListener('pointerup', stopDrag);
  window.addEventListener('pointercancel', stopDrag);
  observedViewport?.addEventListener('resize', scheduleRemeasure);
  observedViewport?.addEventListener('scroll', scheduleRemeasure);
  if (typeof ResizeObserver !== 'undefined' && launcher.value) {
    resizeObserver = new ResizeObserver(scheduleRemeasure);
    resizeObserver.observe(launcher.value);
  }
});

onUnmounted(() => {
  disposed = true;
  stopDrag();
  cancelAnimationFrame(resizeFrame);
  resizeObserver?.disconnect();
  window.removeEventListener('resize', scheduleRemeasure);
  window.removeEventListener('pointermove', moveDrag);
  window.removeEventListener('pointerup', stopDrag);
  window.removeEventListener('pointercancel', stopDrag);
  observedViewport?.removeEventListener('resize', scheduleRemeasure);
  observedViewport?.removeEventListener('scroll', scheduleRemeasure);
});
</script>

<template>
  <Teleport to="body">
    <button ref="launcher" type="button" class="assistant-launcher" :class="{ dragging }" :style="locationStyle" :data-ready="ready" :aria-expanded="expanded" :aria-label="expanded ? '关闭 AI 导诊入口' : '打开 AI 导诊入口'" aria-describedby="assistant-launcher-hint" title="导诊助手 · 可拖动位置" @pointerdown="startDrag" @lostpointercapture="stopDrag" @click="activate" @keydown="onKey">
      <span aria-hidden="true">AI</span><small aria-hidden="true">导诊</small>
    </button>
    <span id="assistant-launcher-hint" class="launcher-sr-only">可拖动调整位置；方向键每次移动16像素，Home恢复右下角，Enter或空格打开或关闭导诊入口。打开后也可点击位置按钮调整。</span>
    <button v-if="ready && expanded" class="launcher-position-button" type="button" :style="positionButtonStyle" :aria-expanded="moveMenu" aria-label="调整导诊按钮位置" aria-controls="assistant-position-controls" @click="moveMenu = !moveMenu">位置</button>
    <section v-if="ready && expanded && moveMenu" id="assistant-position-controls" class="launcher-position-menu" :style="menuStyle" aria-label="调整导诊按钮位置" @keydown.esc="moveMenu=false">
      <b>调整按钮位置</b>
      <div class="launcher-move-grid">
        <button type="button" aria-label="向上移动导诊按钮" @click="nudge(0,-32)">上移</button>
        <button type="button" aria-label="向左移动导诊按钮" @click="nudge(-32,0)">左移</button>
        <button type="button" aria-label="向右移动导诊按钮" @click="nudge(32,0)">右移</button>
        <button type="button" aria-label="向下移动导诊按钮" @click="nudge(0,32)">下移</button>
      </div>
      <div class="launcher-menu-footer"><button type="button" @click="resetPosition">恢复默认</button><button type="button" @click="moveMenu=false">收起</button></div>
    </section>
  </Teleport>
</template>

<style scoped>
.assistant-launcher{position:fixed;z-index:41;width:72px;height:72px;min-width:64px;min-height:64px;padding:0;border:1px solid var(--accent-ink,#153b34);border-radius:50%;display:grid;place-content:center;background:var(--accent,#c1df47);color:var(--accent-ink,#153b34);cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none;scroll-margin-top:env(safe-area-inset-top,0px);scroll-margin-right:env(safe-area-inset-right,0px);scroll-margin-bottom:env(safe-area-inset-bottom,0px);scroll-margin-left:env(safe-area-inset-left,0px);box-shadow:0 3px 12px #153b3426;transform:none!important;transition:background-color .12s ease,box-shadow .12s ease!important}
.assistant-launcher[data-ready="false"]{visibility:hidden}
.assistant-launcher span{font-size:20px;line-height:1;font-weight:800}.assistant-launcher small{margin-top:4px;font-size:13px;line-height:1.2;font-weight:700}
.assistant-launcher:hover{background:var(--accent,#c1df47);box-shadow:0 4px 16px #153b3438}.assistant-launcher.dragging{cursor:grabbing;box-shadow:0 5px 18px #153b3440;transition:none!important}
.assistant-launcher:focus-visible,.launcher-position-button:focus-visible,.launcher-position-menu button:focus-visible{outline:3px solid var(--field,#174642);outline-offset:3px}
.launcher-position-button{position:fixed;z-index:42;width:72px;min-height:44px;border:1px solid var(--field,#174642);border-radius:8px;background:var(--paper,#fff);color:var(--field,#174642);font-size:13px;cursor:pointer}
.launcher-position-menu{position:fixed;z-index:43;box-sizing:border-box;width:184px;overflow:auto;padding:12px;border:1px solid var(--field,#174642);border-radius:10px;background:var(--paper,#fff);color:var(--ink,#173c37);box-shadow:0 4px 20px #173c3726}
.launcher-position-menu b{display:block;font-size:14px;line-height:1.5;margin-bottom:8px}.launcher-move-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px}.launcher-position-menu button{min-height:44px;border:1px solid var(--line,#d4dfd9);border-radius:6px;background:var(--surface,#edf3f1);color:var(--ink,#173c37);font-size:13px;white-space:nowrap;cursor:pointer;padding:6px}.launcher-menu-footer{display:flex;justify-content:space-between;gap:6px;margin-top:8px}.launcher-menu-footer button{flex:1}
.launcher-sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:620px){.assistant-launcher{width:64px;height:64px}}
@media(prefers-reduced-motion:reduce){.assistant-launcher{transition:none!important}}
@media print{.assistant-launcher,.launcher-position-button,.launcher-position-menu,.launcher-sr-only{display:none!important}}
</style>
