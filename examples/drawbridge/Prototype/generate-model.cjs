// Run with Node after changing either source GLB.
const fs = require('fs');
const path = require('path');
const result = {};
for (const version of ['v1', 'v2']) {
  const bytes = fs.readFileSync(path.join(__dirname, `../Art/Exports/deck-${version}.glb`));
  const jsonLength = bytes.readUInt32LE(12);
  const gltf = JSON.parse(bytes.subarray(20, 20 + jsonLength));
  const binary = 20 + jsonLength + 8;
  result[version] = gltf.meshes[0].primitives.map(primitive => {
    const position = gltf.accessors[primitive.attributes.POSITION];
    const positionView = gltf.bufferViews[position.bufferView];
    const index = gltf.accessors[primitive.indices];
    const indexView = gltf.bufferViews[index.bufferView];
    if (position.componentType !== 5126 || index.componentType !== 5123) throw Error('Unsupported GLB accessor');
    const vertices = [], indices = [];
    for (let i = 0; i < position.count * 3; i++) vertices.push(+bytes.readFloatLE(binary + (positionView.byteOffset || 0) + (position.byteOffset || 0) + i * 4).toFixed(4));
    for (let i = 0; i < index.count; i++) indices.push(bytes.readUInt16LE(binary + (indexView.byteOffset || 0) + (index.byteOffset || 0) + i * 2));
    return {vertices, indices, material: primitive.material};
  });
}
fs.writeFileSync(path.join(__dirname, 'model-data.js'), '// Generated from Art/Exports/deck-v1.glb and deck-v2.glb; glTF Y-up.\nwindow.bridgeModels = ' + JSON.stringify(result) + ';\n');
