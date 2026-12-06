import type { Color, Material, Vector3Tuple } from 'three';

import type { Nullable } from '@/types';

/**
 * @description A real-world length in metres. Make one with `metres()`; arithmetic on it
 * gives back a plain number.
 */
export type Metres = number & { readonly __unit: 'metres' };

/**
 * @description A length in the hangar scene's units. Make one from metres with
 * `toSceneUnits()`, or with `sceneUnits()` from other scene lengths.
 */
export type SceneUnits = number & { readonly __unit: 'scene-units' };

/**
 * @description Where a cage's suit stands: its detail is loading (`pending`), failed to
 * load (`offline`), loaded without a height (`no-data`), or loaded with one (`ready`).
 */
export type HangarCageStatus = 'pending' | 'offline' | 'no-data' | 'ready';

/** @description The statuses that light a cage's lamp: every one but `ready`. */
export type CageLampStatus = Exclude<HangarCageStatus, 'ready'>;

/** @description The suit a cage holds. */
export type HangarCageSuit = {
  /** @note The suit's slug, which keys the cage and names its meshes. */
  slug: string;
  name: string;
  modelNumber: Nullable<string>;
};

/** @description The props every marker standing in a cage shares: a lamp or a suit. */
export type CageMarkerProps = {
  /** @description The marker's material, shared by every marker of its kind. */
  material: Material;
  /** @description The centre of its cage's floor, in scene units. */
  position: Vector3Tuple;
  /** @note The suit's slug, which keys its cage and names its mesh. */
  slug: HangarCageSuit['slug'];
};

/** @description A cage whose suit stands in it at its height. */
export type ReadyHangarCage = HangarCageSuit & {
  status: 'ready';
  /** @description The suit's height. */
  heightM: Metres;
};

/** @description A cage with no suit standing in it: its lamp shows why. */
export type LitHangarCage = HangarCageSuit & { status: CageLampStatus };

/** @description One cage on the hangar deck, and the suit it holds. */
export type HangarCage = ReadyHangarCage | LitHangarCage;

/** @description The names of the deck's colours. */
export type DeckPaletteKey =
  | 'floor'
  | 'wall'
  | 'steel'
  | 'hazard'
  | 'hazardInk'
  | 'sodium'
  | 'sky'
  | 'placeholder'
  | 'lampPending'
  | 'lampOffline'
  | 'lampNoData';

/**
 * @description The deck's colours as three.js colours, parsed from the design tokens
 * (`useDeckPalette`) so the scene follows the shift.
 */
export type DeckPalette = Record<DeckPaletteKey, Color>;
