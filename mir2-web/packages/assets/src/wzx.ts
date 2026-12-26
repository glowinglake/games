// Shanda .wzx index reader.
// Crystal LibraryEditor/Graphics/WeMadeLibrary.cs:112-155: for .wzl (type 1) skip a
// 48-byte header, then read int32 LE offsets while 4 bytes remain.
// Bytes 44-47 seem to hold the frame count; we report it but trust the file length.

export const WZX_HEADER_SIZE = 48;

export interface WzxIndex {
  offsets: number[];
  headerCount: number;
}

export function readWzx(bytes: Uint8Array): WzxIndex {
  if (bytes.length < WZX_HEADER_SIZE) throw new Error(`wzx file is too short: ${bytes.length} bytes`);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const count = Math.floor((bytes.length - WZX_HEADER_SIZE) / 4);
  const offsets = new Array<number>(count);
  for (let i = 0; i < count; i++) offsets[i] = view.getInt32(WZX_HEADER_SIZE + i * 4, true);
  return { offsets, headerCount: view.getInt32(44, true) };
}
