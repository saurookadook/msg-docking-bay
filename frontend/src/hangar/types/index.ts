import type { Nullable } from '@/types';

/**
 * @description Where a cage's suit stands: its detail is loading (`pending`), failed to
 * load (`offline`), loaded without a height (`no-data`), or loaded with one (`ready`).
 */
export type HangarCageStatus = 'pending' | 'offline' | 'no-data' | 'ready';

/** @description The statuses that light a cage's lamp: every one but `ready`. */
export type CageLampStatus = Exclude<HangarCageStatus, 'ready'>;

/** @description One cage on the hangar deck, and the suit it holds. */
export type HangarCage = {
  /** @note The suit's slug, which keys the cage and names its meshes. */
  slug: string;
  name: string;
  modelNumber: Nullable<string>;
  status: HangarCageStatus;
  /** @description The suit's height in metres; only a `ready` cage has one. */
  heightM?: number;
};

/**
 * @description The deck's colours as CSS colour strings, read from the design tokens
 * (`useDeckPalette`) so the scene follows the shift.
 */
export type DeckPalette = {
  floor: string;
  wall: string;
  steel: string;
  hazard: string;
  hazardInk: string;
  sodium: string;
  sky: string;
  placeholder: string;
  lampPending: string;
  lampOffline: string;
  lampNoData: string;
};
