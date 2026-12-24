import { useEffect, useMemo } from 'react';
import {
  MeshBasicMaterial,
  MeshStandardMaterial,
  type Color,
  type Material,
} from 'three';

import type { CageLampStatus, DeckPalette } from '@/hangar/types';

/** @description The deck's shared materials: one per surface, and one per lamp state. */
export type SceneMaterials = {
  floor: MeshStandardMaterial;
  wall: MeshStandardMaterial;
  steel: MeshStandardMaterial;
  hazard: MeshStandardMaterial;
  hazardInk: MeshStandardMaterial;
  placeholder: MeshStandardMaterial;
  lamps: Record<CageLampStatus, MeshBasicMaterial>;
};

/** @description Every material in `materials`, surfaces then lamps, each once. */
export function listSceneMaterials({ lamps, ...surfaces }: SceneMaterials): Material[] {
  return [...Object.values(surfaces), ...Object.values(lamps)];
}

/** @description An unlit lamp colour, so the bulb reads as glowing in any light. */
const lamp = (color: Color) => new MeshBasicMaterial({ color, toneMapped: false });

/**
 * @description Builds the deck's materials from the palette, once per palette, and
 * disposes them when the palette changes or the scene unmounts.
 * @note The scene passes these to meshes as props, which R3F never disposes, so this
 * hook owns their disposal.
 */
export function useSceneMaterials(palette: DeckPalette): SceneMaterials {
  const materials = useMemo(
    (): SceneMaterials => ({
      floor: new MeshStandardMaterial({ color: palette.floor, roughness: 0.9 }),
      wall: new MeshStandardMaterial({ color: palette.wall, roughness: 0.95 }),
      steel: new MeshStandardMaterial({
        color: palette.steel,
        metalness: 0.6,
        roughness: 0.5,
      }),
      hazard: new MeshStandardMaterial({ color: palette.hazard, roughness: 0.7 }),
      hazardInk: new MeshStandardMaterial({ color: palette.hazardInk, roughness: 0.7 }),
      placeholder: new MeshStandardMaterial({
        color: palette.placeholder,
        roughness: 0.6,
        transparent: true,
        opacity: 0.85,
      }),
      lamps: {
        'no-data': lamp(palette.lampNoData),
        offline: lamp(palette.lampOffline),
        pending: lamp(palette.lampPending),
      },
    }),
    [palette],
  );

  useEffect(
    () => () => {
      for (const material of listSceneMaterials(materials)) material.dispose();
    },
    [materials],
  );

  return materials;
}
