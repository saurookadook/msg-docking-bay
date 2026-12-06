import { renderHook } from '@testing-library/react';
import { Color, type Material } from 'three';
import { describe, expect, it, vi } from 'vitest';

import type { DeckPalette } from '@/hangar/types';

import { readDeckPalette } from './useDeckPalette';
import { type SceneMaterials, useSceneMaterials } from './useSceneMaterials';

const allMaterials = ({ lamps, ...surfaces }: SceneMaterials): Material[] => [
  ...Object.values(surfaces),
  ...Object.values(lamps),
];

describe('useSceneMaterials', () => {
  it('colours each material from the palette', () => {
    const palette = readDeckPalette();
    const { result } = renderHook(() => useSceneMaterials(palette));

    expect(result.current.steel.color.getHex()).toBe(palette.steel.getHex());
    expect(result.current.placeholder.color.getHex()).toBe(
      palette.placeholder.getHex(),
    );
    expect(result.current.lamps.pending.color.getHex()).toBe(
      palette.lampPending.getHex(),
    );
    expect(result.current.lamps.offline.color.getHex()).toBe(
      palette.lampOffline.getHex(),
    );
    expect(result.current.lamps['no-data'].color.getHex()).toBe(
      palette.lampNoData.getHex(),
    );
    expect(result.current.steel.color).not.toBe(palette.steel);
  });

  it('keeps its materials while the palette is the same', () => {
    const palette = readDeckPalette();
    const { rerender, result } = renderHook(() => useSceneMaterials(palette));
    const firstMaterials = result.current;

    rerender();

    expect(result.current).toBe(firstMaterials);
  });

  it('disposes the old materials when the palette changes', () => {
    const { rerender, result } = renderHook(
      ({ palette }: { palette: DeckPalette }) => useSceneMaterials(palette),
      { initialProps: { palette: readDeckPalette() } },
    );
    const oldMaterials = allMaterials(result.current);
    const disposeSpies = oldMaterials.map((material) => vi.spyOn(material, 'dispose'));

    rerender({ palette: { ...readDeckPalette(), steel: new Color('#ff0000') } });

    expect(result.current.steel.color.getHexString()).toBe('ff0000');
    for (const dispose of disposeSpies) expect(dispose).toHaveBeenCalledOnce();
  });

  it('disposes every material when it unmounts', () => {
    const palette = readDeckPalette();
    const { result, unmount } = renderHook(() => useSceneMaterials(palette));
    const disposeSpies = allMaterials(result.current).map((material) =>
      vi.spyOn(material, 'dispose'),
    );

    unmount();

    expect(disposeSpies).toHaveLength(9);
    for (const dispose of disposeSpies) expect(dispose).toHaveBeenCalledOnce();
  });
});
