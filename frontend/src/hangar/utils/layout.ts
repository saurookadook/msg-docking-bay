import type { Vector3Tuple } from 'three';

import type { Metres, SceneUnits } from '@/hangar/types';

/** @description How many cages stand in one row of the deck. */
export const HANGAR_ROW_SIZE = 6;

/** @description Scene units per metre: the deck is modelled at a tenth of real size. */
export const SCENE_UNITS_PER_METRE = 0.1;

/** @description Marks `value` as a length in metres. */
export function metres(value: number): Metres {
  return value as Metres;
}

/** @description Marks `value` as a length in scene units, as worked out from others. */
export function sceneUnits(value: number): SceneUnits {
  return value as SceneUnits;
}

/** @description Converts metres to scene units. */
export function toSceneUnits(length: Metres): SceneUnits {
  return sceneUnits(length * SCENE_UNITS_PER_METRE);
}

/** @description A cage's frame: room for the 18 m reference suit and more. */
export const CAGE_SIZE_M = {
  width: metres(14),
  depth: metres(12),
  height: metres(24),
} as const;

/** @description Centre-to-centre distance between cages in a row. */
export const CAGE_SPACING_M = metres(16);

/** @description Centre-to-centre distance between rows: a cage and an aisle. */
export const ROW_SPACING_M = metres(28);

/** @description The open floor between the outer cages and the walls. */
export const DECK_MARGIN_M = metres(12);

export const WALL_HEIGHT_M = metres(40);
export const CRANE_RAIL_HEIGHT_M = metres(34);
export const CATWALK_HEIGHT_M = metres(12);
export const SODIUM_LIGHT_HEIGHT_M = metres(30);

/**
 * @description One cage's place on the deck: its row (0 at the front) and column (0 at
 * the left), and where its floor sits.
 */
export type CageSlot = {
  row: number;
  column: number;
  /** @description The centre of the cage's floor, in scene units. */
  position: Vector3Tuple;
};

/** @description The deck's size and rows, in scene units, for a number of cages. */
export type DeckExtents = {
  /** @description How many cages the deck holds. */
  count: number;
  rows: number;
  columns: number;
  width: SceneUnits;
  depth: SceneUnits;
  /** @description The width the cages of a full row span, outer frame to outer frame. */
  rowWidth: SceneUnits;
  /** @description Each row's z, front (nearest the camera) to back. */
  rowZs: SceneUnits[];
};

/**
 * @description Sizes the deck for `count` cages in rows of `HANGAR_ROW_SIZE`, centred on
 * the origin. An empty deck still has one row's worth of floor.
 */
export function deckExtents(count: number): DeckExtents {
  const rows = Math.max(1, Math.ceil(count / HANGAR_ROW_SIZE));
  const columns = Math.max(1, Math.min(count, HANGAR_ROW_SIZE));
  const rowWidthM = (columns - 1) * CAGE_SPACING_M + CAGE_SIZE_M.width;
  const rowDepthM = (rows - 1) * ROW_SPACING_M + CAGE_SIZE_M.depth;
  const rowZs = Array.from({ length: rows }, (_, row) =>
    toSceneUnits(metres(((rows - 1) / 2 - row) * ROW_SPACING_M)),
  );
  return {
    count,
    rows,
    columns,
    width: toSceneUnits(metres(rowWidthM + 2 * DECK_MARGIN_M)),
    depth: toSceneUnits(metres(rowDepthM + 2 * DECK_MARGIN_M)),
    rowWidth: toSceneUnits(metres(rowWidthM)),
    rowZs,
  };
}

/**
 * @description Places `count` cages in rows of `HANGAR_ROW_SIZE`, filling the front row
 * first, left to right. A short last row keeps the full rows' columns.
 */
export function cageSlots({ columns, count, rowZs }: DeckExtents): CageSlot[] {
  return Array.from({ length: count }, (_, index) => {
    const row = Math.floor(index / HANGAR_ROW_SIZE);
    const column = index % HANGAR_ROW_SIZE;
    const x = toSceneUnits(metres((column - (columns - 1) / 2) * CAGE_SPACING_M));
    return { row, column, position: [x, 0, rowZs[row]] };
  });
}

/** @description Two sodium lamps over the aisle in front of each row, in scene units. */
export function sodiumLightPositions({ rowWidth, rowZs }: DeckExtents): Vector3Tuple[] {
  const y = toSceneUnits(SODIUM_LIGHT_HEIGHT_M);
  const zOffset = toSceneUnits(metres(CAGE_SIZE_M.depth / 2 + 4));
  return rowZs.flatMap((z): Vector3Tuple[] => [
    [-(rowWidth / 4), y, z + zOffset],
    [rowWidth / 4, y, z + zOffset],
  ]);
}

/** @description Where the camera starts and how far the orbit controls let it go. */
export type DeckCameraLayout = {
  position: Vector3Tuple;
  target: Vector3Tuple;
  minDistance: SceneUnits;
  maxDistance: SceneUnits;
  /** @description The lowest the camera may orbit, from straight down: above the deck. */
  maxPolarAngle: number;
};

/**
 * @description Frames the whole deck from above the front edge, looking down the rows.
 */
export function deckCameraLayout({ depth, width }: DeckExtents): DeckCameraLayout {
  const span = Math.max(width, depth);
  const target: Vector3Tuple = [0, toSceneUnits(metres(8)), 0];
  const position: Vector3Tuple = [0, span * 0.55, depth / 2 + span * 0.6];
  const distance = Math.hypot(position[1] - target[1], position[2] - target[2]);
  return {
    position,
    target,
    minDistance: toSceneUnits(metres(20)),
    maxDistance: sceneUnits(distance * 1.6),
    maxPolarAngle: Math.PI * 0.45,
  };
}
