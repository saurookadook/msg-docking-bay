import { useEffect, useState } from 'react';
import { Color } from 'three';

import type { DeckPalette, DeckPaletteKey } from '@/hangar/types';

/**
 * @description The token each palette colour reads, and the colour it falls back to when
 * the read comes back unresolved (jsdom, or a token that is not defined). The fallbacks
 * are the Night shift's values.
 */
export const DECK_PALETTE_TOKENS: Record<
  DeckPaletteKey,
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

// NOTE: `Object.keys` types its keys as `string`; these are the token record's own keys.
const DECK_PALETTE_KEYS = Object.keys(DECK_PALETTE_TOKENS) as DeckPaletteKey[];

/**
 * @description Reads every palette token as a computed colour, parsed into a three.js
 * colour. The tokens hold `light-dark()` pairs, which resolve only on an element, so it
 * reads them through the `color` of a hidden probe element.
 */
export function readDeckPalette(): DeckPalette {
  const probe = document.createElement('span');
  probe.hidden = true;
  document.body.append(probe);
  function readColor(key: DeckPaletteKey): Color {
    const { fallback, token } = DECK_PALETTE_TOKENS[key];
    probe.style.color = `var(${token})`;
    const color = getComputedStyle(probe).color;
    const isResolved = color !== '' && !color.startsWith('var(');
    return new Color(isResolved ? color : fallback);
  }
  const palette: DeckPalette = {
    floor: readColor('floor'),
    wall: readColor('wall'),
    steel: readColor('steel'),
    hazard: readColor('hazard'),
    hazardInk: readColor('hazardInk'),
    sodium: readColor('sodium'),
    sky: readColor('sky'),
    placeholder: readColor('placeholder'),
    lampPending: readColor('lampPending'),
    lampOffline: readColor('lampOffline'),
    lampNoData: readColor('lampNoData'),
  };
  probe.remove();
  return palette;
}

const isSamePalette = (a: DeckPalette, b: DeckPalette) =>
  DECK_PALETTE_KEYS.every((key) => a[key].getHex() === b[key].getHex());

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
