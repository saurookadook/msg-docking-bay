import type { ENTITY_KINDS, HANGAR_GATE_MESSAGES, MODES, SHIFTS } from '@/constants';

export type Nullable<T> = T | null;

/** @description A deck shift, which picks the color scheme (`SHIFTS`). */
export type Shift = (typeof SHIFTS)[number];

/** @description A deck mode, which picks the wiki or hangar view (`MODES`). */
export type Mode = (typeof MODES)[number];

/**
 * @description Why the hangar is shut (`HANGAR_GATE_MESSAGES`): the browser has no
 * WebGL2, the visitor prefers reduced motion, or the scene's WebGL context was lost.
 */
export type HangarGateReason = keyof typeof HANGAR_GATE_MESSAGES;

/**
 * @description What the root route's loader resolved for this page load
 * (`resolveLanding`): the mode to show, and why hangar was refused or dropped, if it was.
 */
export type Landing = {
  mode: Mode;
  notice: Nullable<HangarGateReason>;
};

/** @description A kind of catalog entity that has its own pages (`ENTITY_KINDS`). */
export type EntityKind = keyof typeof ENTITY_KINDS;

/**
 * @description Every route param in the app (REACT-27). Each is the entity's current slug.
 * @note Slugs, not IDs: the API's public key is the slug (`catalog-read-api.md` D2).
 */
export type AppParams = {
  [Kind in EntityKind as `${Kind}Slug`]?: string;
};
