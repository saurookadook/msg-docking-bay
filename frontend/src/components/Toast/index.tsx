import classNames from 'classnames';
import { useEffect } from 'react';

import { HazardStripe, StatusLamp, type LampStatus } from '@/components';
import { TOAST_AUTO_DISMISS_MS } from '@/constants';

import './styles.css';

export type ToastTone = 'info' | 'warning';

const TONE_LAMPS: Record<ToastTone, { label: string; status: LampStatus }> = {
  info: { label: 'Notice', status: 'standby' },
  warning: { label: 'Warning', status: 'alert' },
};

export type ToastProps = React.HTMLAttributes<HTMLDivElement> & {
  /** @description Show the toast. Closed, only its empty status region is rendered. */
  isOpen: boolean;
  /**
   * @description Called when the dismiss button is pressed or the timer runs out. Pass a
   * stable callback (`useCallback`): a new one restarts the timer.
   */
  onDismiss: () => void;
  /** @description How long the toast stays up, in milliseconds. */
  autoDismissMs?: number;
  tone?: ToastTone;
};

/**
 * @description A message pinned to the bottom-right of the screen, read out politely as a
 * status, that dismisses itself after `autoDismissMs` or from its dismiss button.
 * Controlled: the caller owns `isOpen` and closes it in `onDismiss`.
 * @note The `role="status"` region is always mounted and stays empty while closed, so
 * screen readers announce the message when it opens. `className` and other HTML
 * attributes go on the toast box inside it, which exists only while open.
 * @note A stand-in until a component library replaces it (F10 in `docs/plans/frontend.md`);
 * its props mirror a library toast's so the swap touches one call site. It never takes
 * focus, so it has no Escape shortcut; the dismiss button is in the tab order.
 */
export function Toast({
  autoDismissMs = TOAST_AUTO_DISMISS_MS,
  children,
  className,
  isOpen,
  onDismiss,
  tone = 'info',
  ...props
}: ToastProps) {
  useEffect(() => {
    if (!isOpen) {
      return undefined;
    }
    const timeoutID = setTimeout(onDismiss, autoDismissMs);
    return () => clearTimeout(timeoutID);
  }, [autoDismissMs, isOpen, onDismiss]);

  const lamp = TONE_LAMPS[tone];

  return (
    <div className="toast-region" role="status">
      {isOpen && (
        <div className={classNames('toast', tone, className)} {...props}>
          {tone === 'warning' && <HazardStripe />}
          <div className="toast-body">
            <StatusLamp status={lamp.status}>{lamp.label}</StatusLamp>
            <p className="toast-message">{children}</p>
            <button
              className="toast-dismiss stencil-label"
              onClick={onDismiss}
              type="button"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
