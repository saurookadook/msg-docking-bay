import { useStore } from '@react-three/fiber';
import ReactThreeTestRenderer from '@react-three/test-renderer';
import { act } from 'react';
import {
  Matrix4,
  Vector3,
  type HemisphereLight,
  type InstancedMesh,
  type Mesh,
  type MeshBasicMaterial,
  type Object3D,
  type PointLight,
  type Scene,
} from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { mockHangarCages, mockSmallHangarCages } from '@/__mocks__/hangarMocks';
import type { HangarCage } from '@/hangar/types';
import {
  cageSlots,
  deckExtents,
  metres,
  readDeckPalette,
  toSceneUnits,
} from '@/hangar/utils';

import { HangarSet } from '.';

type Renderer = Awaited<ReturnType<typeof ReactThreeTestRenderer.create>>;

let renderer: Renderer | undefined;

async function renderSet(cages: HangarCage[]): Promise<Scene> {
  renderer = await ReactThreeTestRenderer.create(
    <HangarSet cages={cages} palette={readDeckPalette()} />,
  );
  return renderer.scene.instance as Scene;
}

function getObject<T extends Object3D>({
  name,
  scene,
}: {
  name: string;
  scene: Scene;
}): T {
  const object = scene.getObjectByName(name);
  if (object == null) throw new Error(`[getObject] : No object named '${name}'`);
  return object as T;
}

function findByNamePrefix({
  prefix,
  scene,
}: {
  prefix: string;
  scene: Scene;
}): Object3D[] {
  const found: Object3D[] = [];
  scene.traverse((object) => {
    if (object.name.startsWith(prefix)) found.push(object);
  });
  return found;
}

function instancePosition({
  index,
  mesh,
}: {
  index: number;
  mesh: InstancedMesh;
}): Vector3 {
  const matrix = new Matrix4();
  mesh.getMatrixAt(index, matrix);
  return new Vector3().setFromMatrixPosition(matrix);
}

describe('HangarSet', () => {
  // NOTE: the test renderer calls React's `act` directly, which warns unless the
  // environment says it supports `act` (Testing Library sets this only inside its own).
  // `setupTests` unstubs it after each test.
  beforeEach(() => {
    vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
  });

  afterEach(async () => {
    await renderer?.unmount();
    renderer = undefined;
  });

  describe('when the palette changes', () => {
    it('asks the on-demand canvas for a frame', async () => {
      let store: ReturnType<typeof useStore> | undefined;
      function StoreProbe() {
        store = useStore();
        return null;
      }
      const palette = readDeckPalette();
      renderer = await ReactThreeTestRenderer.create(
        <>
          <StoreProbe />
          <HangarSet cages={mockSmallHangarCages} palette={palette} />
        </>,
      );
      const invalidate = vi.fn();
      // NOTE: a frame already drawn stops R3F invalidating on prop changes, as on a
      // running canvas, so only the scene's own requests reach the spy. The swap
      // re-runs every effect that depends on `invalidate`, so the spy starts clear.
      act(() => {
        store!.setState((state) => ({
          internal: { ...state.internal, frames: 1 },
          invalidate,
        }));
      });
      invalidate.mockClear();

      await renderer.update(
        <>
          <StoreProbe />
          <HangarSet cages={mockSmallHangarCages} palette={readDeckPalette()} />
        </>,
      );

      expect(invalidate).toHaveBeenCalledOnce();
    });
  });

  describe('when the deck is full', () => {
    it('draws one cage frame per cage, at its slot', async () => {
      const scene = await renderSet(mockHangarCages);
      const frames = getObject<InstancedMesh>({ name: 'cage-frames', scene });
      const slots = cageSlots(deckExtents(mockHangarCages.length));

      expect(frames.count).toBe(24);
      expect(
        instancePosition({ index: 7, mesh: frames }).distanceTo(
          new Vector3(...slots[7].position),
        ),
      ).toBeLessThan(1e-6);
    });

    it('lays a catwalk and a hazard stripe along each row', async () => {
      const scene = await renderSet(mockHangarCages);

      expect(getObject<InstancedMesh>({ name: 'catwalks', scene }).count).toBe(4);
      expect(getObject<InstancedMesh>({ name: 'hazard-strips', scene }).count).toBe(4);
      expect(
        getObject<InstancedMesh>({ name: 'hazard-bars', scene }).count,
      ).toBeGreaterThan(4);
    });

    it('builds the deck floor and its walls', async () => {
      const scene = await renderSet(mockHangarCages);
      const floor = getObject<Mesh>({ name: 'deck-floor', scene });
      const { depth, width } = deckExtents(24);

      expect(floor.scale.x).toBeCloseTo(width);
      expect(floor.scale.z).toBeCloseTo(depth);
      for (const wall of ['deck-wall-back', 'deck-wall-left', 'deck-wall-right']) {
        expect(getObject({ name: wall, scene })).toBeDefined();
      }
    });

    it('lights the deck with sodium lamps and a hemisphere fill', async () => {
      const scene = await renderSet(mockHangarCages);
      const palette = readDeckPalette();
      const sodiumLights = findByNamePrefix({
        prefix: 'sodium-light-',
        scene,
      }) as PointLight[];

      expect(sodiumLights).toHaveLength(8);
      expect(sodiumLights[0].color.getHex()).toBe(palette.sodium.getHex());
      expect(
        getObject<HemisphereLight>({ name: 'hemisphere-light', scene }).isLight,
      ).toBe(true);
      expect(getObject({ name: 'ambient-light', scene })).toBeDefined();
    });

    it('hangs the crane over the deck', async () => {
      const scene = await renderSet(mockHangarCages);
      const crane = getObject({ name: 'crane', scene });

      expect(crane.children.map(({ name }) => name)).toEqual([
        'crane-rail-left',
        'crane-rail-right',
        'crane-bridge',
        'crane-hoist',
        'crane-cable',
      ]);
    });

    it('frames the deck with its camera', async () => {
      const scene = await renderSet(mockHangarCages);

      expect(getObject({ name: 'deck-camera', scene }).position.z).toBeGreaterThan(
        deckExtents(24).depth / 2,
      );
    });
  });

  describe('when each cage is in a different state', () => {
    it('stands a placeholder only in ready cages, scaled to the height', async () => {
      const scene = await renderSet(mockSmallHangarCages);
      const placeholders = findByNamePrefix({
        prefix: 'mech-placeholder-',
        scene,
      }) as Mesh[];
      const zaku = getObject<Mesh>({ name: 'mech-placeholder-ms-06-zaku-ii', scene });

      expect(placeholders.map(({ name }) => name)).toEqual([
        'mech-placeholder-rx-78-2-gundam',
        'mech-placeholder-ms-06-zaku-ii',
      ]);
      expect(zaku.scale.y).toBeCloseTo(toSceneUnits(metres(17.5)));
      expect(zaku.position.y).toBeCloseTo(toSceneUnits(metres(17.5)) / 2);
      expect(zaku.position.x).toBeCloseTo(cageSlots(deckExtents(5))[1].position[0]);
      expect(zaku.material).toBe(placeholders[0].material);
    });

    it('lights a lamp on each cage that is not ready, coloured by its status', async () => {
      const scene = await renderSet(mockSmallHangarCages);
      const palette = readDeckPalette();
      const lamps = findByNamePrefix({ prefix: 'cage-lamp-', scene }) as Mesh[];
      const lampState = (lamp: Mesh) => [
        lamp.name,
        lamp.userData.status,
        (lamp.material as MeshBasicMaterial).color.getHex(),
      ];

      expect(lamps.map(lampState)).toEqual([
        ['cage-lamp-msm-07-zgok', 'pending', palette.lampPending.getHex()],
        ['cage-lamp-ms-09-dom', 'offline', palette.lampOffline.getHex()],
        ['cage-lamp-rgm-79-gm', 'no-data', palette.lampNoData.getHex()],
      ]);
    });
  });

  describe('when the cages change', () => {
    it('redraws the deck for the new count', async () => {
      const scene = await renderSet(mockSmallHangarCages);

      await renderer?.update(
        <HangarSet cages={mockHangarCages} palette={readDeckPalette()} />,
      );

      expect(getObject<InstancedMesh>({ name: 'cage-frames', scene }).count).toBe(24);
      expect(getObject<InstancedMesh>({ name: 'catwalks', scene }).count).toBe(4);
    });
  });
});
