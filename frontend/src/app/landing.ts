import {
  replace,
  type LoaderFunctionArgs,
  type ShouldRevalidateFunction,
} from 'react-router';

import { MODE_SEARCH_PARAM } from '@/constants';
import type { Landing } from '@/types';
import {
  clearHangarNotice,
  hangarGateShutReason,
  isMode,
  isReducedMotionPreferred,
  isWebGL2Supported,
  readHangarNotice,
  readStoredMode,
  storeHangarNotice,
  storeMode,
} from '@/utils';

/**
 * @description The root route's loader: works out the mode a page load lands in, from
 * `?view`, the stored mode and the hangar gate (hangar-mode-scene.md Decisions 3 and 4),
 * before anything renders, so the first paint already shows it (REACT-26).
 * - **`?view=hangar|wiki`:** stores that mode, then redirects (`replace`) to the same
 * URL without `view`. Hangar with the gate shut is refused: wiki is stored, and the
 * reason is stored as the notice, so the redirected load shows it.
 * - **Otherwise:** lands in the stored mode. A stored hangar with the gate shut is
 * refused the same way: wiki is stored and the reason is the notice. Else the notice
 * is whatever a mid-visit drop stored before reloading. Either way the stored notice is
 * cleared, so it shows once.
 * @returns a redirect for a valid `?view`; otherwise the `Landing`. A `view` that is
 * not a mode stays in the URL and is ignored.
 * @note It lives beside the router, not in `utils/`, because it is route code that
 * returns a React Router redirect, and `utils/` holds framework-agnostic helpers
 * (REACT-1). `shouldRevalidateLanding` keeps it to the first load.
 */
export function resolveLanding({ request }: LoaderFunctionArgs): Landing | Response {
  const url = new URL(request.url);
  const shutReason = hangarGateShutReason({
    hasWebGL2: isWebGL2Supported(),
    isReducedMotion: isReducedMotionPreferred(),
  });
  const viewParam = url.searchParams.get(MODE_SEARCH_PARAM);

  if (isMode(viewParam)) {
    if (viewParam === 'hangar' && shutReason != null) {
      storeMode('wiki');
      storeHangarNotice(shutReason);
    } else {
      storeMode(viewParam);
    }
    url.searchParams.delete(MODE_SEARCH_PARAM);
    return replace(`${url.pathname}${url.search}${url.hash}`);
  }

  const storedMode = readStoredMode();
  const storedNotice = readHangarNotice();
  clearHangarNotice();
  if (storedMode === 'hangar' && shutReason != null) {
    storeMode('wiki');
    return { mode: 'wiki', notice: shutReason };
  }
  return { mode: storedMode, notice: storedNotice };
}

/**
 * @description Never re-runs the root loader after the first load. The landing belongs
 * to the page load: re-running it on an in-app navigation (a new search param, say)
 * would read storage again, and could show a notice twice.
 * @note A mode change reloads the page (`pageReload`), which runs the loader afresh.
 */
export const shouldRevalidateLanding: ShouldRevalidateFunction = () => false;
