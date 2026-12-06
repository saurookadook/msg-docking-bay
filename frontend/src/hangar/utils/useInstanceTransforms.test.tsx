import ReactThreeTestRenderer from '@react-three/test-renderer';
import { type InstancedMesh, Matrix4, Quaternion, Vector3 } from 'three';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { type InstanceTransform, useInstanceTransforms } from './useInstanceTransforms';

const transforms: InstanceTransform[] = [
  { position: [1, 2, 3] },
  { position: [-1, 0, 0], rotationY: Math.PI / 2, scale: [2, 3, 4] },
];

function Instances({ isAttached }: { isAttached: boolean }) {
  const meshRef = useInstanceTransforms(transforms);
  return (
    <instancedMesh
      args={[undefined, undefined, transforms.length]}
      name="instances"
      ref={isAttached ? meshRef : undefined}
    />
  );
}

describe('useInstanceTransforms', () => {
  // NOTE: the test renderer calls React's `act` directly (see HangarSet's tests).
  beforeEach(() => {
    vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
  });

  it("writes each transform into the mesh's instance matrices", async () => {
    const renderer = await ReactThreeTestRenderer.create(<Instances isAttached />);
    const mesh = renderer.scene.instance.getObjectByName('instances') as InstancedMesh;
    const matrix = new Matrix4();
    const [position, rotation, scale] = [
      new Vector3(),
      new Quaternion(),
      new Vector3(),
    ];

    mesh.getMatrixAt(1, matrix);
    matrix.decompose(position, rotation, scale);

    expect(position.toArray()).toEqual([-1, 0, 0]);
    expect(scale.toArray().map((value) => Number(value.toFixed(5)))).toEqual([2, 3, 4]);
    expect(rotation.angleTo(new Quaternion())).toBeCloseTo(Math.PI / 2);
    expect(mesh.boundingSphere).not.toBeNull();
    await renderer.unmount();
  });

  it('does nothing while the ref is not attached', async () => {
    const renderer = await ReactThreeTestRenderer.create(
      <Instances isAttached={false} />,
    );
    const mesh = renderer.scene.instance.getObjectByName('instances') as InstancedMesh;
    const matrix = new Matrix4();

    mesh.getMatrixAt(0, matrix);

    expect(matrix.equals(new Matrix4())).toBe(true);
    await renderer.unmount();
  });
});
