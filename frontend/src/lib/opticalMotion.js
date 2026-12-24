/**
 * Optical Darkroom Micro-Interaction Engine
 * - Pointer-tracked specular rim highlight on .lens / .button controls
 * - Subtle calibrated 3D optical tilt (±3deg max) + glass sheen on portrait cards
 * - Strictly mouse-only, rAF-throttled, respects prefers-reduced-motion
 */

const TILT_SELECTOR = '.print, .proofs > article, .user-photo, .preset-choices > button, .template-option, .result-card';
const LIGHT_SELECTOR = '.lens, .button';
const MAX_TILT_DEG = 3.2;

export function createOpticalMotion(rootGetter) {
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let activeTiltEl = null;
  let rafId = 0;
  let pendingEvent = null;

  function resetTilt(el) {
    if (!el) return;
    el.style.setProperty('--tilt-x', '0deg');
    el.style.setProperty('--tilt-y', '0deg');
    el.style.setProperty('--sheen-opacity', '0');
    el.classList.remove('optical-tilting');
  }

  function flush() {
    rafId = 0;
    const event = pendingEvent;
    pendingEvent = null;
    if (!event || reducedMotion.matches || event.pointerType !== 'mouse') return;

    const target = event.target;
    if (!(target instanceof Element)) return;

    // 1. Specular light on buttons & lens pills
    const lightEl = target.closest(LIGHT_SELECTOR);
    if (lightEl) {
      const rect = lightEl.getBoundingClientRect();
      lightEl.style.setProperty('--light-x', `${event.clientX - rect.left}px`);
      lightEl.style.setProperty('--light-y', `${event.clientY - rect.top}px`);
    }

    // 2. Subtle optical 3D tilt & sheen on portrait/gallery cards
    const card = target.closest(TILT_SELECTOR);
    if (activeTiltEl && activeTiltEl !== card) {
      resetTilt(activeTiltEl);
      activeTiltEl = null;
    }
    if (!card) return;

    const rect = card.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const nx = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
    const ny = Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height));
    const tiltY = ((nx - 0.5) * 2 * MAX_TILT_DEG).toFixed(2);
    const tiltX = ((0.5 - ny) * 2 * MAX_TILT_DEG).toFixed(2);

    card.style.setProperty('--tilt-x', `${tiltX}deg`);
    card.style.setProperty('--tilt-y', `${tiltY}deg`);
    card.style.setProperty('--sheen-x', `${(nx * 100).toFixed(1)}%`);
    card.style.setProperty('--sheen-y', `${(ny * 100).toFixed(1)}%`);
    card.style.setProperty('--sheen-opacity', '1');
    card.classList.add('optical-tilting');
    activeTiltEl = card;
  }

  function onPointerMove(event) {
    if (reducedMotion.matches || event.pointerType !== 'mouse') return;
    pendingEvent = event;
    if (!rafId) rafId = requestAnimationFrame(flush);
  }

  function onPointerLeave() {
    if (activeTiltEl) {
      resetTilt(activeTiltEl);
      activeTiltEl = null;
    }
  }

  function onMotionChange() {
    if (reducedMotion.matches && activeTiltEl) {
      resetTilt(activeTiltEl);
      activeTiltEl = null;
    }
  }

  function bind() {
    const root = typeof rootGetter === 'function' ? rootGetter() : document;
    root?.addEventListener('pointermove', onPointerMove, { passive: true });
    root?.addEventListener('pointerleave', onPointerLeave, { passive: true });
    reducedMotion.addEventListener('change', onMotionChange);
  }

  function dispose() {
    if (rafId) cancelAnimationFrame(rafId);
    const root = typeof rootGetter === 'function' ? rootGetter() : document;
    root?.removeEventListener('pointermove', onPointerMove);
    root?.removeEventListener('pointerleave', onPointerLeave);
    reducedMotion.removeEventListener('change', onMotionChange);
    onPointerLeave();
  }

  return { bind, dispose };
}
