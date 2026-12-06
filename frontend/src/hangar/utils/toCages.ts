import type { MobileSuitCardEntity, MobileSuitDetailEntity } from '@/api';
import type { CageLampStatus, HangarCage } from '@/hangar/types';
import type { DetailsBySlug } from '@/store';
import { lineupHeight, selectSpecSheet } from '@/utils';

import { metres } from './layout';

/**
 * @description One cage per suit card, in the cards' order, each in the state of its
 * suit's detail: `pending` while it waits or loads, `offline` once it failed, `no-data`
 * when it loaded without a height, and `ready`, with `heightM`, when it has one.
 * @note The height is read from the spec sheet the suit's dossier shows without a
 * `?spec=` (`selectSpecSheet`), through `lineupHeight`: the overall height, or else the
 * head height, as the dossier's height lineup draws it.
 */
export function toCages({
  cards,
  detailsBySlug,
}: {
  cards: readonly Pick<MobileSuitCardEntity, 'model_number' | 'name' | 'slug'>[];
  detailsBySlug: Partial<DetailsBySlug<MobileSuitDetailEntity>>;
}): HangarCage[] {
  return cards.map(({ model_number: modelNumber, name, slug }): HangarCage => {
    const detailState = detailsBySlug[slug];
    const cage = { modelNumber, name, slug };
    if (detailState?.errorMessage != null) return { ...cage, status: 'offline' };
    if (detailState?.detail == null) return { ...cage, status: 'pending' };
    const { selected } = selectSpecSheet({
      sheets: detailState.detail.spec_sheets,
      spec: null,
    });
    const height = lineupHeight(selected?.sheet ?? null);
    if (height == null) return { ...cage, status: 'no-data' };
    return { ...cage, heightM: metres(height.metres), status: 'ready' };
  });
}

// NOTE: a fixed locale, so the list reads the same everywhere (and in tests).
const metresFormat = new Intl.NumberFormat('en', { maximumFractionDigits: 2 });

const STATUS_WORDS: Record<CageLampStatus, string> = {
  'no-data': 'No height on file',
  offline: 'Offline',
  pending: 'Scanning',
};

/**
 * @description What the cage list says of a cage: its suit's height (`18 m`), or its
 * status in words while it has none.
 */
export function cageReadout(cage: HangarCage): string {
  if (cage.status === 'ready') return `${metresFormat.format(cage.heightM)} m`;
  return STATUS_WORDS[cage.status];
}
