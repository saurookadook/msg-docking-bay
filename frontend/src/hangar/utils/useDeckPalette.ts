import { useEffect, useState } from 'react';

import type { DeckPalette } from '@/hangar/types';

/**
 * @description The token each palette colour reads, and the colour it falls back to when
 * the read comes back unresolved (jsdom, or a token that is not defined). The fallbacks
 * are the Night shift's values.
 */
export const DECK_PALETTE_TOKENS: Record<
  keyof DeckPalette,
  { token: `--${string}`; fallback: string }
> = {
  floor: { token: '--color-surface-sunken', fallback: '#0b0d0f' },
  wall: { token: '--color-surface', fallback: '#121518' },
  steel: { token: '--color-border-strong', fallback: '#8a8f94' },
  hazard: { token: '--color-accent', fallback: '#ffc21a' },
  hazardInk: { token: '--color-accent-contrast', fallback: '#121518' },
  sodium: { token: '--color-accent', fallback: '#ffc21a' },
  sky: { token: '--color-surface-raised', fallback: '#1b1f24' },
  placeholder: { token: '--color-hologram', fallback: '#5fe3ff' },
  lampPending: { token: '--color-readout-alt', fallback: '#ffb347' },
  lampOffline: { token: '--color-danger', fallback: '#ff6a5e' },
  lampNoData: { token: '--color-text-muted', fallback: '#a8a290' },
};

const DARK_SCHEME_QUERY = '(prefers-color-scheme: dark)';

/**
 * @description Reads every palette token as a computed colour. The tokens hold
 * `light-dark()` pairs, which resolve only on an element, so it reads them through the
 * `color` of a hidden probe element.
 */
export function readDeckPalette(): DeckPalette {
  const probe = document.createElement('span');
  probe.hidden = true;
  document.body.append(probe);
  const entries = Object.entries(DECK_PALETTE_TOKENS).map(
    ([key, { fallback, token }]) => {
      probe.style.color = `var(${token})`;
      const color = getComputedStyle(probe).color;
      const isResolved = color !== '' && !color.startsWith('var(');
      return [key, isResolved ? color : fallback];
    },
  );
  probe.remove();
  return Object.fromEntries(entries) as DeckPalette;
}

const isSamePalette = (a: DeckPalette, b: DeckPalette) =>
  Object.keys(DECK_PALETTE_TOKENS).every(
    (key) => a[key as keyof DeckPalette] === b[key as keyof DeckPalette],
  );

/**
 * @description The deck's colours, read from the design tokens. Re-reads when the shift
 * (`<html data-shift>`) or the OS colour scheme changes.
 * @note A changed palette re-renders the scene with new colour props, and R3F
 * invalidates a `frameloop="demand"` canvas whenever it applies props.
 */
export function useDeckPalette(): DeckPalette {
  const [palette, setPalette] = useState(readDeckPalette);

  useEffect(() => {
    function handleSchemeChange() {
      const readPalette = readDeckPalette();
      setPalette((current) =>
        isSamePalette(current, readPalette) ? current : readPalette,
      );
    }

    const observer = new MutationObserver(handleSchemeChange);
    observer.observe(document.documentElement, {
      attributeFilter: ['data-shift'],
      attributes: true,
    });
    const mediaQueryList =
      typeof window.matchMedia === 'function'
        ? window.matchMedia(DARK_SCHEME_QUERY)
        : null;
    mediaQueryList?.addEventListener('change', handleSchemeChange);

    return () => {
      observer.disconnect();
      mediaQueryList?.removeEventListener('change', handleSchemeChange);
    };
  }, []);

  return palette;
}
