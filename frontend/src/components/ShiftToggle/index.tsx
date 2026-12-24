import { SegmentedToggle } from '@/components';
import { SHIFTS } from '@/constants';
import { setShift, useAppStore } from '@/store';
import type { Shift } from '@/types';

const SHIFT_LABELS: Record<Shift, string> = {
  auto: 'Auto',
  day: 'Day',
  night: 'Night',
};

const SHIFT_OPTIONS = SHIFTS.map((shift) => ({
  value: shift,
  label: SHIFT_LABELS[shift],
}));

export type ShiftToggleProps = Omit<
  React.HTMLAttributes<HTMLFieldSetElement>,
  'onChange'
>;

/**
 * @description The deck's shift breaker: Auto follows the OS color scheme, Day forces
 * light and Night forces dark. The choice is stored for the next visit.
 */
export function ShiftToggle(props: ShiftToggleProps) {
  const { appState, appDispatch } = useAppStore();

  function handleShiftChange(shift: Shift) {
    setShift({ dispatch: appDispatch, shift });
  }

  return (
    <SegmentedToggle
      legend="Shift"
      onChange={handleShiftChange}
      options={SHIFT_OPTIONS}
      value={appState.preferences.shift}
      {...props}
    />
  );
}
