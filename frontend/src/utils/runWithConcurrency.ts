import { sharedLog } from './logger';

const logger = sharedLog.getLogger('runWithConcurrency');

/**
 * @description Runs `tasks` in order, at most `limit` at once, starting the next as each
 * one settles. Once `signal` is aborted no new task starts; those already running finish.
 * @returns a promise that resolves once every started task has settled
 * @note A task that rejects (or throws) is logged at `error` and the queue goes on: its
 * failure is the task's own business, so the run never rejects because of it.
 * @note A `limit` that is not a positive integer rejects the run with an `Error`.
 * @example
 * ```ts
 * const controller = new AbortController();
 * void runWithConcurrency({ limit: 4, signal: controller.signal, tasks });
 * controller.abort(); // the running tasks finish; no more start
 * ```
 */
export async function runWithConcurrency({
  limit,
  signal,
  tasks,
}: {
  limit: number;
  signal?: AbortSignal;
  tasks: (() => Promise<unknown>)[];
}): Promise<void> {
  if (!Number.isInteger(limit) || limit < 1) {
    throw new Error(
      `[runWithConcurrency] : 'limit' must be a positive integer. Received '${limit}' (type '${typeof limit}')`,
    );
  }

  // NOTE: one iterator shared by every worker, so each task is taken exactly once.
  const queue = tasks.values();

  async function work(): Promise<void> {
    for (const task of queue) {
      if (signal?.aborted === true) return;
      try {
        await task();
      } catch (error) {
        const err = error instanceof Error ? error : new Error(String(error));
        logger.error('[runWithConcurrency] : A task rejected; the queue goes on', err);
      }
    }
  }

  const workerCount = Math.min(limit, tasks.length);
  await Promise.all(Array.from({ length: workerCount }, work));
}
