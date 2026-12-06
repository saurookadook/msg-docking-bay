import { BoxGeometry, SphereGeometry } from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

import type { Metres } from '@/hangar/types';

import { CAGE_SIZE_M, CATWALK_HEIGHT_M, metres, toSceneUnits } from './layout';

// NOTE: these geometries are shared by every mount and live as long as the chunk, so
// nothing disposes them. R3F disposes only the objects it creates from JSX, never a
// geometry passed in as a prop or an argument.

/** @description A 1 × 1 × 1 box; meshes size it with `scale`. */
export const UNIT_BOX_GEOMETRY = new BoxGeometry(1, 1, 1);

/** @description The bulb of a cage's status lamp. */
export const LAMP_GEOMETRY = new SphereGeometry(toSceneUnits(metres(1.2)), 12, 8);

const BEAM_M = metres(0.8);

/** @description A box of `size`, moved so its centre is `at`. */
function beam({
  at: [x, y, z],
  size: [width, height, depth],
}: {
  at: [Metres, Metres, Metres];
  size: [Metres, Metres, Metres];
}): BoxGeometry {
  return new BoxGeometry(
    toSceneUnits(width),
    toSceneUnits(height),
    toSceneUnits(depth),
  ).translate(toSceneUnits(x), toSceneUnits(y), toSceneUnits(z));
}

function buildCageFrame(): ReturnType<typeof mergeGeometries> {
  const { depth, height, width } = CAGE_SIZE_M;
  // NOTE: where each corner post's centre sits, inset half a beam from the frame's edge.
  const postX = width / 2 - BEAM_M / 2;
  const postZ = depth / 2 - BEAM_M / 2;
  const topY = metres(height - BEAM_M / 2);
  const corners = [
    [-postX, -postZ],
    [postX, -postZ],
    [-postX, postZ],
    [postX, postZ],
  ].map(([x, z]) => [metres(x), metres(z)] as const);
  const posts = corners.map(([x, z]) =>
    beam({ size: [BEAM_M, height, BEAM_M], at: [x, metres(height / 2), z] }),
  );
  const crossBeams = [-postZ, postZ].map((z) =>
    beam({ size: [width, BEAM_M, BEAM_M], at: [metres(0), topY, metres(z)] }),
  );
  // NOTE: the side rails at catwalk height stand in for the cage's fold-out gantries.
  const sideRails = [topY, CATWALK_HEIGHT_M].flatMap((y) =>
    [-postX, postX].map((x) =>
      beam({ size: [BEAM_M, BEAM_M, depth], at: [metres(x), y, metres(0)] }),
    ),
  );
  return mergeGeometries([...posts, ...crossBeams, ...sideRails]);
}

/** @description One cage's frame in scene units, its floor centred on the origin. */
export const CAGE_FRAME_GEOMETRY = buildCageFrame();
