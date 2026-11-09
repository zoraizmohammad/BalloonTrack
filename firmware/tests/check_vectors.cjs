const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const fixture = JSON.parse(fs.readFileSync(
  path.join(__dirname, '..', 'fixtures', 'protocol_v1.json'), 'utf8'));

function crc32(bytes) {
  let crc = 0xffffffff;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

for (const vector of fixture.vectors) {
  const frame = Buffer.from(vector.frame_hex, 'hex');
  const payload = Buffer.from(vector.payload_hex, 'hex');
  assert.equal(frame.readUInt16BE(0), 0xb754);
  assert.equal(frame[2], 1);
  assert.equal(frame[3], vector.type);
  assert.equal(frame.readUInt16LE(4), payload.length);
  assert.equal(frame.readUInt32LE(6), vector.session);
  assert.equal(frame.readUInt32LE(10), vector.sequence);
  assert.deepEqual(frame.subarray(14, -4), payload);
  assert.equal(frame.readUInt32LE(frame.length - 4), crc32(frame.subarray(2, -4)));
  console.log(`${vector.name} valid`);
}
