import type { MobileSuitCardEntity, MobileSuitDetailEntity } from '@/api';
import type { HangarCage, HangarCageStatus } from '@/hangar/types';
import type { DetailsBySlug } from '@/store';
import { lineupHeight } from '@/utils';

/**
 * @description One cage per suit card, in the cards' order, each in the state of its
 * suit's detail: `pending` while it waits or loads, `offline` once it failed, `no-data`
 * when it loaded without a height, and `ready`, with `heightM`, when it has one.
 * @note The height is read from the suit's first spec sheet, the one its dossier shows
 * without a `?spec=` (`selectSpecSheetIndex`), through `lineupHeight`: the overall
 * height, or else the head height, as the dossier's height lineup draws it.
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
    const height = lineupHeight(detailState.detail.spec_sheets[0] ?? null);
    if (height == null) return { ...cage, status: 'no-data' };
    return { ...cage, heightM: height.metres, status: 'ready' };
  });
}

// NOTE: a fixed locale, so the list reads the same everywhere (and in tests).
const metresFormat = new Intl.NumberFormat('en', { maximumFractionDigits: 2 });

const STATUS_WORDS: Record<Exclude<HangarCageStatus, 'ready'>, string> = {
  'no-data': 'No height on file',
  offline: 'Offline',
  pending: 'Scanning',
};

/**
 * @description What the cage list says of a cage: its suit's height (`18 m`), or its
 * status in words while it has none.
 */
export function cageReadout({ heightM, status }: HangarCage): string {
  if (status === 'ready' && heightM != null) return `${metresFormat.format(heightM)} m`;
  return status === 'ready' ? STATUS_WORDS['no-data'] : STATUS_WORDS[status];
}
