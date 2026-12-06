import { lazy, Suspense, useCallback } from 'react';

import { StatusLamp } from '@/components';
import { dropHangarMode, useAppStore, useMode } from '@/store';

import { WikiHome } from './components';

// NOTE: the one value import from `@/hangar` (REACT-1), so three.js stays in its own chunk.
const HangarDeck = lazy(() =>
  import('@/hangar').then((hangar) => ({ default: hangar.HangarDeck })),
);

/**
 * @description The home page: the welcome panel and bay directory in wiki mode, or the
 * hangar deck, loaded on demand, in hangar mode.
 * @note The mode is `hangar` only while the hangar gate is open (`resolveLanding`,
 * `useHangarMode`), and `useMode` has it from the first render, so a hangar landing
 * never renders the welcome panel. If the deck loses its WebGL context, the page drops
 * to wiki mode and reloads.
 */
export function Home() {
  const { appDispatch } = useAppStore();
  const mode = useMode();

  // NOTE: kept stable: `HangarScene` listens for the context loss in a ref callback,
  // which re-attaches its listener whenever this handler changes.
  const handleContextLost = useCallback(
    function handleContextLost() {
      dropHangarMode({ dispatch: appDispatch, reason: 'context-lost' });
    },
    [appDispatch],
  );

  if (mode === 'wiki') return <WikiHome />;

  return (
    <section aria-labelledby="hangar-home-title" id="hangar-home">
      <h2 className="visually-hidden" id="hangar-home-title">
        Hangar deck
      </h2>
      <Suspense
        fallback={
          <p role="status">
            <StatusLamp status="busy">Opening the hangar</StatusLamp>
          </p>
        }
      >
        <HangarDeck onContextLost={handleContextLost} />
      </Suspense>
    </section>
  );
}
