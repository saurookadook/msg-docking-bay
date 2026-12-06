import type { HangarGateReason, Nullable } from '@/types';

/** @description The media query that matches when the visitor prefers reduced motion. */
const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

/**
 * @description Probes for WebGL2 by asking a throwaway canvas for a `webgl2` context,
 * then releases that context so the probe does not hold one of the browser's few slots.
 * @returns `false` when the browser has no WebGL2, or creating the context throws
 */
export function isWebGL2Supported(): boolean {
  try {
    const context = document.createElement('canvas').getContext('webgl2');
    if (context == null) return false;
    context.getExtension('WEBGL_lose_context')?.loseContext();
    return true;
  } catch {
    return false;
  }
}

/**
 * @description Whether the visitor prefers reduced motion.
 * @returns `false` when the browser has no `matchMedia` (no preference)
 */
export function isReducedMotionPreferred(): boolean {
  if (typeof window.matchMedia !== 'function') return false;
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

/**
 * @description Why the hangar gate is shut, given what the browser offers: it opens only
 * with WebGL2 and no reduced-motion preference (hangar-mode-scene.md Decision 4).
 * @returns `null` when the gate is open; a missing WebGL2 wins over reduced motion
 */
export function hangarGateShutReason({
  hasWebGL2,
  isReducedMotion,
}: {
  hasWebGL2: boolean;
  isReducedMotion: boolean;
}): Nullable<HangarGateReason> {
  if (!hasWebGL2) return 'no-webgl2';
  if (isReducedMotion) return 'reduced-motion';
  return null;
}

/**
 * @description Calls `onChange` whenever the reduced-motion preference changes.
 * @returns the unsubscribe function; a no-op when the browser has no `matchMedia`
 */
export function subscribeToReducedMotion(onChange: () => void): () => void {
  if (typeof window.matchMedia !== 'function') return () => {};
  const mediaQueryList = window.matchMedia(REDUCED_MOTION_QUERY);
  mediaQueryList.addEventListener('change', onChange);
  return () => {
    mediaQueryList.removeEventListener('change', onChange);
  };
}
