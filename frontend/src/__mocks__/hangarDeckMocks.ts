// NOTE: the hangar deck's Mirage fixtures, kept apart from `endpoints.ts`. The shared
// fixtures hold four suits, all with heights; the deck needs more than a full deck of
// suits, and some whose details fail or give no height.
import { Response as MirageResponse, type Server } from 'miragejs';

import type { MobileSuitCardEntity, MobileSuitDetailEntity } from '@/api';

import { paginate } from './endpoints';
import {
  mockMobileSuitDetails,
  mockMobileSuits,
  mockRx782Gundam,
  mockRx782GundamBaseSheet,
  mockRx782GundamDetail,
} from './mobileSuitMocks';

/** @description How many suits the deck fixtures list: two more than a full deck. */
const MOCK_DECK_SUIT_COUNT = 26;

/** @description The made-up suits whose detail request fails with a 500. */
export const mockDeckOfflineSlugs: readonly string[] = ['deck-suit-10', 'deck-suit-17'];

/** @description The made-up suit whose one spec sheet gives no height. */
export const mockDeckHeightlessSheetSlug = 'deck-suit-08';

/** @description The made-up suit with no spec sheet at all. */
export const mockDeckNoSheetSlug = 'deck-suit-21';

/** @description The made-up suit with no model number. */
export const mockDeckUnnumberedSlug = 'deck-suit-24';

/** @description How a made-up suit differs from the rest of the deck. */
type DeckSuitQuirk = 'heightless-sheet' | 'no-sheet' | 'offline' | 'unnumbered';

/** @description Every made-up suit with a quirk, keyed by slug: the one place to look. */
const MOCK_DECK_SUIT_QUIRKS: ReadonlyMap<string, DeckSuitQuirk> = new Map([
  ...mockDeckOfflineSlugs.map((slug): [string, DeckSuitQuirk] => [slug, 'offline']),
  [mockDeckHeightlessSheetSlug, 'heightless-sheet'],
  [mockDeckNoSheetSlug, 'no-sheet'],
  [mockDeckUnnumberedSlug, 'unnumbered'],
]);

/**
 * @description A made-up suit height in metres for `seed`: 12 m to 40 m as the seed
 * runs across a deck. The cage and deck fixtures share it.
 */
export function createSuitHeightMock(seed: number): number {
  return 12 + ((seed * 7) % 29);
}

function deckSuitCard(place: number): MobileSuitCardEntity {
  const number = String(place).padStart(2, '0');
  const slug = `deck-suit-${number}`;
  return {
    ...mockRx782Gundam,
    model_number:
      MOCK_DECK_SUIT_QUIRKS.get(slug) === 'unnumbered' ? null : `DS-${number}`,
    name: `Deck Suit ${number}`,
    name_ja: null,
    slug,
  };
}

function deckSuitDetail({
  card,
  place,
}: {
  card: MobileSuitCardEntity;
  place: number;
}): MobileSuitDetailEntity {
  const heightlessSheet = {
    ...mockRx782GundamBaseSheet,
    head_height_m: null,
    overall_height_m: null,
  };
  const specSheets = (function () {
    switch (MOCK_DECK_SUIT_QUIRKS.get(card.slug)) {
      case 'heightless-sheet':
        return [heightlessSheet];
      case 'no-sheet':
        return [];
      default:
        return [{ ...heightlessSheet, overall_height_m: createSuitHeightMock(place) }];
    }
  })();
  return { ...mockRx782GundamDetail, ...card, relations: [], spec_sheets: specSheets };
}

/**
 * @description The made-up suits after the shared fixtures, each with its 1-based place
 * in the deck, which numbers its card and seeds its height.
 */
const MOCK_DECK_SUIT_ENTRIES: readonly { card: MobileSuitCardEntity; place: number }[] =
  Array.from({ length: MOCK_DECK_SUIT_COUNT - mockMobileSuits.length }, (_, index) => {
    const place = mockMobileSuits.length + index + 1;
    return { card: deckSuitCard(place), place };
  });

/**
 * @description The deck's suits, in list order: the four shared fixtures, then made-up
 * "Deck Suit" cards up to `MOCK_DECK_SUIT_COUNT`.
 */
export const mockDeckSuits: readonly MobileSuitCardEntity[] = [
  ...mockMobileSuits,
  ...MOCK_DECK_SUIT_ENTRIES.map(({ card }) => card),
];

/** @description Every deck suit's detail but the offline ones', keyed by slug. */
export const mockDeckSuitDetails: Readonly<Record<string, MobileSuitDetailEntity>> = {
  ...mockMobileSuitDetails,
  ...Object.fromEntries(
    MOCK_DECK_SUIT_ENTRIES.filter(
      ({ card }) => MOCK_DECK_SUIT_QUIRKS.get(card.slug) !== 'offline',
    ).map(({ card, place }) => [card.slug, deckSuitDetail({ card, place })]),
  ),
};

/**
 * @description Mirage overrides for the deck: `/mobile-suits` pages `mockDeckSuits`, and
 * `/mobile-suits/{slug}` answers from `mockDeckSuitDetails`, with a 500 for the offline
 * suits. Pass `detailTiming` to hold the detail responses back.
 */
export function createDeckRoutesMock({
  detailTiming,
}: { detailTiming?: number } = {}): (server: Server) => void {
  return (server: Server) => {
    server.get('/mobile-suits', (_schema, request) => paginate(mockDeckSuits, request));
    server.get(
      '/mobile-suits/:mobile_suit_slug',
      (_schema, { params }) => {
        const slug = params['mobile_suit_slug'] ?? '';
        if (MOCK_DECK_SUIT_QUIRKS.get(slug) === 'offline') {
          return new MirageResponse(500, {}, { detail: 'The cage sensor is down.' });
        }
        const detail = mockDeckSuitDetails[slug];
        return detail === undefined
          ? new MirageResponse(404, {}, { detail: 'Mobile suit not found' })
          : { data: detail };
      },
      { timing: detailTiming },
    );
  };
}
