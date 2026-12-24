import { describe, expect, it, vi } from 'vitest';

import { sharedLog } from './logger';
import { runWithConcurrency } from './runWithConcurrency';

/**
 * @description `count` tasks that each wait for the test to settle them, and a record of
 * how many run at once.
 */
function createDeferredTasksMock(count: number) {
  const settlers: { reject: (error: Error) => void; resolve: () => void }[] = [];
  const startedIndexes: number[] = [];
  let runningCount = 0;
  let maxRunningCount = 0;

  const tasks = Array.from(
    { length: count },
    (_, index) => () =>
      new Promise<void>((resolve, reject) => {
        startedIndexes.push(index);
        runningCount += 1;
        maxRunningCount = Math.max(maxRunningCount, runningCount);
        const settle = () => {
          runningCount -= 1;
        };
        settlers[index] = {
          reject: (error) => {
            settle();
            reject(error);
          },
          resolve: () => {
            settle();
            resolve();
          },
        };
      }),
  );

  function settler(index: number) {
    const found = settlers[index];
    if (found == null) throw new Error(`[settler] : Task '${index}' has not started`);
    return found;
  }

  return {
    maxRunningCount: () => maxRunningCount,
    settler,
    startedIndexes,
    tasks,
  };
}

/** @description Lets the queue's awaits run, so it can start its next tasks. */
const flushPromises = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe('runWithConcurrency', () => {
  it('runs every task, never more than `limit` at once', async () => {
    const { maxRunningCount, settler, startedIndexes, tasks } =
      createDeferredTasksMock(7);

    const run = runWithConcurrency({ limit: 3, tasks });
    expect(startedIndexes).toEqual([0, 1, 2]);

    for (let index = 0; index < 7; index += 1) {
      settler(index).resolve();
      await flushPromises();
      expect(maxRunningCount()).toBeLessThanOrEqual(3);
    }
    await run;

    expect(startedIndexes).toEqual([0, 1, 2, 3, 4, 5, 6]);
    expect(maxRunningCount()).toBe(3);
  });

  it('resolves at once with no tasks', async () => {
    await expect(runWithConcurrency({ limit: 4, tasks: [] })).resolves.toBeUndefined();
  });

  describe('when the signal is aborted', () => {
    it('starts no new task, and lets the running ones finish', async () => {
      const { settler, startedIndexes, tasks } = createDeferredTasksMock(5);
      const controller = new AbortController();
      const run = runWithConcurrency({ limit: 2, signal: controller.signal, tasks });

      controller.abort();
      settler(0).resolve();
      settler(1).resolve();
      await run;

      expect(startedIndexes).toEqual([0, 1]);
    });

    it('starts nothing when aborted before the run', async () => {
      const { startedIndexes, tasks } = createDeferredTasksMock(3);

      await runWithConcurrency({ limit: 2, signal: AbortSignal.abort(), tasks });

      expect(startedIndexes).toEqual([]);
    });
  });

  describe('when a task fails', () => {
    it('logs the rejection and goes on with the queue, without rejecting', async () => {
      const errorSpy = vi
        .spyOn(sharedLog.getLogger('runWithConcurrency'), 'error')
        .mockImplementation(() => undefined);
      const { settler, startedIndexes, tasks } = createDeferredTasksMock(3);
      const run = runWithConcurrency({ limit: 1, tasks });
      const taskError = new Error('task failed');

      settler(0).reject(taskError);
      await flushPromises();
      settler(1).resolve();
      await flushPromises();
      settler(2).resolve();

      await expect(run).resolves.toBeUndefined();
      expect(startedIndexes).toEqual([0, 1, 2]);
      expect(errorSpy).toHaveBeenCalledWith(
        '[runWithConcurrency] : A task rejected; the queue goes on',
        taskError,
      );
    });

    it('logs a rejection that is not an Error as one', async () => {
      const errorSpy = vi
        .spyOn(sharedLog.getLogger('runWithConcurrency'), 'error')
        .mockImplementation(() => undefined);
      const rejectingTask = vi
        .fn<() => Promise<void>>()
        .mockRejectedValue('task failed');

      await runWithConcurrency({ limit: 1, tasks: [rejectingTask] });

      expect(errorSpy).toHaveBeenCalledWith(
        '[runWithConcurrency] : A task rejected; the queue goes on',
        new Error('task failed'),
      );
    });

    it('treats a task that throws as one that rejected', async () => {
      vi.spyOn(sharedLog.getLogger('runWithConcurrency'), 'error').mockImplementation(
        () => undefined,
      );
      const secondTask = vi.fn(() => Promise.resolve());

      await runWithConcurrency({
        limit: 1,
        tasks: [
          () => {
            throw new Error('thrown before a promise');
          },
          secondTask,
        ],
      });

      expect(secondTask).toHaveBeenCalledOnce();
    });
  });

  it.each([0, -1, 1.5, Number.NaN])('rejects a limit of %s', async (limit) => {
    await expect(runWithConcurrency({ limit, tasks: [] })).rejects.toThrow(
      `[runWithConcurrency] : 'limit' must be a positive integer. Received '${limit}' (type 'number')`,
    );
  });
});
