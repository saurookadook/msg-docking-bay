import { useThree } from '@react-three/fiber';
import { useEffect, useMemo } from 'react';

import type { DeckPalette, HangarCage } from '@/hangar/types';
import {
  cageSlots,
  deckCameraLayout,
  deckExtents,
  sodiumLightPositions,
  useSceneMaterials,
} from '@/hangar/utils';

import { CageLamp } from '../CageLamp';
import { Cages } from '../Cages';
import { CameraRig } from '../CameraRig';
import { Catwalks } from '../Catwalks';
import { Crane } from '../Crane';
import { Deck } from '../Deck';
import { Lighting } from '../Lighting';
import { MechPlaceholder } from '../MechPlaceholder';

export type HangarSetProps = {
  cages: HangarCage[];
  palette: DeckPalette;
};

/**
 * @description Everything inside the hangar's `<Canvas>`: the camera, lights, deck,
 * cages, catwalks and crane, and each cage's placeholder suit or status lamp.
 */
export function HangarSet({ cages, palette }: HangarSetProps) {
  const count = cages.length;
  // NOTE: memoized on the count so the instanced meshes rewrite their matrices only when
  // the deck changes size. The deck is sized once, and the rest is laid out from it.
  const layout = useMemo(() => {
    const extents = deckExtents(count);
    return {
      cameraLayout: deckCameraLayout(extents),
      extents,
      slots: cageSlots(extents),
      sodiumPositions: sodiumLightPositions(extents),
    };
  }, [count]);
  const materials = useSceneMaterials(palette);
  const { cameraLayout, extents, slots, sodiumPositions } = layout;
  const invalidate = useThree((state) => state.invalidate);

  // NOTE: the canvas renders on demand, so a new palette asks for a frame.
  useEffect(() => {
    invalidate();
  }, [invalidate, palette]);

  return (
    <>
      <CameraRig layout={cameraLayout} />
      <Lighting palette={palette} sodiumPositions={sodiumPositions} />
      <Deck extents={extents} materials={materials} />
      <Cages material={materials.steel} slots={slots} />
      <Catwalks extents={extents} material={materials.steel} />
      <Crane extents={extents} material={materials.steel} />
      {cages.map((cage, index) => {
        const { position } = slots[index];
        if (cage.status !== 'ready') {
          return (
            <CageLamp
              key={cage.slug}
              material={materials.lamps[cage.status]}
              position={position}
              slug={cage.slug}
              status={cage.status}
            />
          );
        }
        return (
          <MechPlaceholder
            heightM={cage.heightM}
            key={cage.slug}
            material={materials.placeholder}
            position={position}
            slug={cage.slug}
          />
        );
      })}
    </>
  );
}
