import classNames from 'classnames';
import { useState } from 'react';

import { EntityLink, StatusLamp } from '@/components';
import { HangarScene } from '@/hangar/HangarScene';
import { cageReadout, toCages } from '@/hangar/utils';
import {
  fetchMobileSuit,
  fetchMobileSuits,
  selectMobileSuitDetails,
  useCatalogDetails,
  useCatalogList,
  type AppState,
  type BaseAction,
} from '@/store';

import './styles.css';

/** @description How many suits the deck holds: the first page of the suits list. */
const DECK_CAGE_COUNT = 24;

/** @description The deck's API query: its first page, with no filters. */
const DECK_QUERY = `limit=${DECK_CAGE_COUNT}`;

// NOTE: the deck reads no search params, so the URL never filters or pages it.
const NO_LIST_KEYS: readonly string[] = [];

const DECK_LABEL = 'MS deck 01';

/** @description Loads the deck's page of suits, whatever the URL holds. */
function fetchDeckSuits({ dispatch }: BaseAction & { query: string }): Promise<void> {
  return fetchMobileSuits({ dispatch, query: DECK_QUERY });
}

const selectMobileSuits = (appState: AppState) => appState.mobileSuits.list;

// NOTE: the deck's styles hang on the figure's `id`, so callers can't set it.
export type HangarDeckProps = Omit<
  React.HTMLAttributes<HTMLElement>,
  'children' | 'id'
> & {
  /** @description Called when the browser takes the scene's WebGL context away. */
  onContextLost: () => void;
};

/**
 * @description The hangar deck: the first 24 suits, each in its cage at its height,
 * loaded four details at a time. The scene is an image to assistive technology; the
 * caption lists every cage, with a link to its suit, and shows once focus enters it.
 * @note The suits list slice is shared with the suits roster, and a new request keeps
 * the stored rows until its own arrive. So the deck shows the stored page only when it
 * is the deck's own: already loaded when the deck mounted, or answering its request.
 */
export function HangarDeck({ className, onContextLost, ...props }: HangarDeckProps) {
  const list = useCatalogList({
    fetchList: fetchDeckSuits,
    keys: NO_LIST_KEYS,
    selectList: selectMobileSuits,
  });
  // NOTE: a snapshot taken once, at mount: whether the deck's page was already stored
  // and settled then. It never updates, so a later refetch does not hide the deck.
  const [wasStoredPageSettledAtMount] = useState(
    list.query === DECK_QUERY && !list.requestInProgress,
  );
  const isDeckPage =
    list.query === DECK_QUERY &&
    (wasStoredPageSettledAtMount || !list.requestInProgress);
  const cards = isDeckPage ? list.items : [];
  const detailsBySlug = useCatalogDetails({
    fetchDetail: fetchMobileSuit,
    selectDetails: selectMobileSuitDetails,
    slugs: cards.map(({ slug }) => slug),
  });

  if (isDeckPage && list.errorMessage != null) {
    return (
      <p className={classNames(className)} role="alert" {...props}>
        {list.errorMessage}
      </p>
    );
  }

  if (!isDeckPage || list.meta == null) {
    return (
      <p className={classNames(className)} role="status" {...props}>
        <StatusLamp status="busy">Scanning the deck</StatusLamp>
      </p>
    );
  }

  const cages = toCages({ cards, detailsBySlug });
  const cageCount = `${cages.length} ${cages.length === 1 ? 'cage' : 'cages'}`;

  return (
    <figure className={classNames(className)} {...props} id="hangar-deck">
      <HangarScene
        cages={cages}
        className="hangar-deck-scene"
        label={`${DECK_LABEL}: ${cageCount}`}
        onContextLost={onContextLost}
      />
      <figcaption className="hangar-deck-cages visually-hidden">
        <ol>
          {cages.map((cage) => (
            <li key={cage.slug}>
              <EntityLink kind="mobileSuit" slug={cage.slug}>
                {cage.name}
              </EntityLink>
              {cage.modelNumber != null && (
                <span className="meta-note">{cage.modelNumber}</span>
              )}
              <span>{cageReadout(cage)}</span>
            </li>
          ))}
        </ol>
      </figcaption>
    </figure>
  );
}
