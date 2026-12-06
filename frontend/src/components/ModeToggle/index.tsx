import classNames from 'classnames';
import { useId } from 'react';

import { MODES } from '@/constants';
import type { Mode } from '@/types';

import './styles.css';

const MODE_LABELS: Record<Mode, string> = {
  hangar: 'Hangar',
  wiki: 'Wiki',
};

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
export function ModeToggle({
  className,
  mode,
  onModeChange,
  ...props
}: ModeToggleProps) {
  const inputIDPrefix = useId();

  return (
    <fieldset className={classNames('mode-toggle', className)} {...props}>
      <legend className="stencil-label">View</legend>
      {MODES.map((option) => {
        const inputID = `${inputIDPrefix}-${option}`;
        return (
          <div className="mode-toggle-option" key={option}>
            <input
              checked={option === mode}
              id={inputID}
              name={`${inputIDPrefix}-mode`}
              onChange={() => onModeChange(option)}
              type="radio"
              value={option}
            />
            <label htmlFor={inputID}>{MODE_LABELS[option]}</label>
          </div>
        );
      })}
    </fieldset>
  );
}
