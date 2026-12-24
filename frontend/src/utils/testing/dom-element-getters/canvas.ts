/** @description The `<canvas>` inside `container`, which has no role of its own. */
export function getCanvas(container: HTMLElement): HTMLCanvasElement {
  const canvas = container.querySelector('canvas');
  if (canvas == null) throw new Error(`[getCanvas] : No canvas rendered`);
  return canvas;
}
