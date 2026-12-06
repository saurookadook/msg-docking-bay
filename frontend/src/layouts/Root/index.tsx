import { useEffect } from 'react';
import { Link, Outlet, useLoaderData } from 'react-router';

import { HazardStripe, ModeToggle, ShiftToggle, StatusLamp, Toast } from '@/components';
import { ENTITY_KINDS, HANGAR_GATE_MESSAGES } from '@/constants';
import { hydrateShift, useAppStore, useHangarMode } from '@/store';
import type { EntityKind, Landing } from '@/types';

import { BaySign } from './components';

// NOTE: `Object.keys` types its result as string[]; these are ENTITY_KINDS' own keys.
const BAY_KINDS = Object.keys(ENTITY_KINDS) as EntityKind[];

/**
 * @description The app shell, dressed as the MS deck: a status bar, the bay signs, the
 * current route's page, and a footer with the fan-project disclaimer and source credits.
 * @note It runs the deck's mode (`useHangarMode`) from the landing its route's loader
 * resolved (`resolveLanding`): the view toggle, the notice over a page with no hangar
 * view, and the Toast saying why hangar was refused or dropped.
 */
export function Root() {
  const { appDispatch } = useAppStore();
  const landing = useLoaderData<Landing>();
  const { dismissNotice, isHangarViewOffline, mode, notice, requestMode } =
    useHangarMode({ landing });

  useEffect(() => {
    hydrateShift({ dispatch: appDispatch });
  }, [appDispatch]);

  return (
    <div id="app-shell">
      <header className="deck-status-bar">
        <h1>
          <Link to="/">MSG Docking Bay</Link>
        </h1>
        <StatusLamp status="online">Deck online</StatusLamp>
        <ModeToggle mode={mode} onModeChange={requestMode} />
        <ShiftToggle />
      </header>
      <HazardStripe />
      <nav aria-label="Bays" className="bay-signs">
        <ul>
          {BAY_KINDS.map((kind) => (
            <li key={kind}>
              <BaySign
                isCommissioned={ENTITY_KINDS[kind].isCommissioned}
                kind={kind}
                label={ENTITY_KINDS[kind].navLabel}
              />
            </li>
          ))}
        </ul>
      </nav>
      <main>
        {isHangarViewOffline && (
          <p role="status">
            <StatusLamp status="offline">
              Hangar view for this bay is offline — showing wiki view
            </StatusLamp>
          </p>
        )}
        <Outlet />
      </main>
      <footer className="deck-footer">
        <p>
          MSG Docking Bay is an unofficial fan project. It is not affiliated with or
          endorsed by Sunrise, Bandai Namco or any holder of the Gundam rights.
        </p>
        <p>
          Catalog facts come from the{' '}
          <a href="https://gundam.fandom.com/" rel="external noreferrer">
            Gundam Wiki
          </a>{' '}
          (CC BY-SA) and Wikidata (CC0); every page credits its own sources.
        </p>
        <p>
          <Link to="/health-check">Deck systems</Link>
        </p>
      </footer>
      <Toast isOpen={notice != null} onDismiss={dismissNotice} tone="warning">
        {notice != null && HANGAR_GATE_MESSAGES[notice]}
      </Toast>
    </div>
  );
}

/**
 * @description What the root route shows while its loader resolves the landing
 * (`resolveLanding`): nothing.
 * @note The loader only reads and writes storage, so it settles within a tick; any
 * placeholder would only flicker.
 */
export function RootPending() {
  return null;
}
