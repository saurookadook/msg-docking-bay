import { useSearchParams } from 'react-router';

import type { MobileSuitSpecSheetEntity } from '@/api';
import { selectSpecSheet, SPEC_PARAM, type SpecSheetSelection } from '@/utils';

/** @description The spec sheet the URL's `?spec=` picks, among all the suit's sheets. */
export function useSpecSheetSelection(
  sheets: readonly MobileSuitSpecSheetEntity[],
): SpecSheetSelection {
  const [searchParams] = useSearchParams();
  return selectSpecSheet({ sheets, spec: searchParams.get(SPEC_PARAM) });
}
