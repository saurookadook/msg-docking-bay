import { SegmentedToggle } from '@/components';
import { MODES } from '@/constants';
import type { Mode } from '@/types';

const MODE_LABELS: Record<Mode, string> = {
  hangar: 'Hangar',
  wiki: 'Wiki',
};

const MODE_OPTIONS = MODES.map((mode) => ({ value: mode, label: MODE_LABELS[mode] }));

export type ModeToggleProps = Omit<
  React.HTMLAttributes<HTMLFieldSetElement>,
  'onChange'
> & {
  /** @description The mode the deck shows, which is checked. */
  mode: Mode;
  /**
   * @description Called with the mode the visitor picks. The toggle stays on `mode`
   * until the caller changes it, so a refused pick leaves it where it was.
   */
  onModeChange: (mode: Mode) => void;
};

/**
 * @description The deck's view breaker, beside the shift breaker: Wiki shows the pages,
 * Hangar the three.js deck.
 */
export function ModeToggle({ mode, onModeChange, ...props }: ModeToggleProps) {
  return (
    <SegmentedToggle
      legend="View"
      onChange={onModeChange}
      options={MODE_OPTIONS}
      value={mode}
      {...props}
    />
  );
}
