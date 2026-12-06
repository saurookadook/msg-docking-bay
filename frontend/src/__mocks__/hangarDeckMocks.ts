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
export const MOCK_DECK_OFFLINE_SLUGS: readonly string[] = [
  'deck-suit-10',
  'deck-suit-17',
];

/** @description The made-up suits whose details give no height: one sheet without, or none. */
export const MOCK_DECK_NO_DATA_SLUGS: readonly string[] = [
  'deck-suit-08',
  'deck-suit-21',
];

/** @description The made-up suit with no model number. */
export const MOCK_DECK_UNNUMBERED_SLUG = 'deck-suit-24';

function deckSuitCard(place: number): MobileSuitCardEntity {
  const number = String(place).padStart(2, '0');
  const slug = `deck-suit-${number}`;
  return {
    ...mockRx782Gundam,
    model_number: slug === MOCK_DECK_UNNUMBERED_SLUG ? null : `DS-${number}`,
    name: `Deck Suit ${number}`,
    name_ja: null,
    slug,
  };
}

/**
 * @description The deck's suits, in list order: the four shared fixtures, then made-up
 * "Deck Suit" cards up to `MOCK_DECK_SUIT_COUNT`.
 */
export const mockDeckSuits: readonly MobileSuitCardEntity[] = [
  ...mockMobileSuits,
  ...Array.from({ length: MOCK_DECK_SUIT_COUNT - mockMobileSuits.length }, (_, index) =>
    deckSuitCard(mockMobileSuits.length + index + 1),
  ),
];

/** @description A made-up suit's height in metres: 12 m to 40 m across the deck. */
export function mockDeckSuitHeight(place: number): number {
  return 12 + ((place * 7) % 29);
}

function deckSuitDetail({
  card,
  place,
}: {
  card: MobileSuitCardEntity;
  place: number;
}): MobileSuitDetailEntity {
  const noHeight = {
    ...mockRx782GundamBaseSheet,
    head_height_m: null,
    overall_height_m: null,
  };
  const specSheets = (function () {
    if (card.slug === MOCK_DECK_NO_DATA_SLUGS[0]) return [noHeight];
    if (card.slug === MOCK_DECK_NO_DATA_SLUGS[1]) return [];
    return [{ ...noHeight, overall_height_m: mockDeckSuitHeight(place) }];
  })();
  return { ...mockRx782GundamDetail, ...card, relations: [], spec_sheets: specSheets };
}

/** @description Every deck suit's detail but the offline ones', keyed by slug. */
export const mockDeckSuitDetails: Readonly<Record<string, MobileSuitDetailEntity>> = {
  ...mockMobileSuitDetails,
  ...Object.fromEntries(
    mockDeckSuits
      .slice(mockMobileSuits.length)
      .flatMap((card, index) =>
        MOCK_DECK_OFFLINE_SLUGS.includes(card.slug)
          ? []
          : [
              [
                card.slug,
                deckSuitDetail({ card, place: mockMobileSuits.length + index + 1 }),
              ],
            ],
      ),
  ),
};

/**
 * @description Mirage overrides for the deck: `/mobile-suits` pages `mockDeckSuits`, and
 * `/mobile-suits/{slug}` answers from `mockDeckSuitDetails`, with a 500 for the offline
 * suits. Pass `detailTiming` to hold the detail responses back.
 */
export function mockDeckRoutes({ detailTiming }: { detailTiming?: number } = {}): (
  server: Server,
) => void {
  return (server: Server) => {
    server.get('/mobile-suits', (_schema, request) => paginate(mockDeckSuits, request));
    server.get(
      '/mobile-suits/:mobile_suit_slug',
      (_schema, { params }) => {
        const slug = params['mobile_suit_slug'] ?? '';
        if (MOCK_DECK_OFFLINE_SLUGS.includes(slug)) {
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
