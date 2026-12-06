import classNames from 'classnames';
import { useId } from 'react';

import './styles.css';

export type SegmentedToggleOption<Value extends string> = {
  /** @description The option's value, passed to `onChange` when it is picked. */
  value: Value;
  /** @description The text on the option's segment. */
  label: string;
};

export type SegmentedToggleProps<Value extends string> = Omit<
  React.HTMLAttributes<HTMLFieldSetElement>,
  'onChange'
> & {
  /** @description The group's stencilled name, which also names it for AT. */
  legend: string;
  /** @description The segments, in order. */
  options: readonly SegmentedToggleOption<Value>[];
  /** @description The value whose segment is checked. */
  value: Value;
  /**
   * @description Called with the value the visitor picks. The toggle stays on `value`
   * until the caller changes it.
   */
  onChange: (value: Value) => void;
};

/**
 * @description A breaker-style row of radio segments, one checked at a time. Controlled:
 * `value` decides which segment is checked.
 */
export function SegmentedToggle<Value extends string>({
  className,
  legend,
  onChange,
  options,
  value,
  ...props
}: SegmentedToggleProps<Value>) {
  const inputIDPrefix = useId();

  return (
    <fieldset className={classNames('segmented-toggle', className)} {...props}>
      <legend className="stencil-label">{legend}</legend>
      {options.map((option) => {
        const inputID = `${inputIDPrefix}-${option.value}`;
        return (
          <div className="segmented-toggle-option" key={option.value}>
            <input
              checked={option.value === value}
              id={inputID}
              name={inputIDPrefix}
              onChange={() => onChange(option.value)}
              type="radio"
              value={option.value}
            />
            <label htmlFor={inputID}>{option.label}</label>
          </div>
        );
      })}
    </fieldset>
  );
}
