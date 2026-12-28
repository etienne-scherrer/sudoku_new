// Enough for the scanner, and well below the 5 MB upload limit in nginx
const MAX_SIDE = 1600;

export function fitWithin(width, height, max) {
  const scale = Math.min(1, max / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

export async function shrinkPhoto(file) {
  try {
    const photo = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const size = fitWithin(photo.width, photo.height, MAX_SIDE);
    if (size.width === photo.width) return file;

    const canvas = Object.assign(document.createElement('canvas'), size);
    canvas.getContext('2d').drawImage(photo, 0, 0, size.width, size.height);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.9));
    return blob ?? file;
  } catch {
    // The server may still read a format that this browser cannot
    return file;
  }
}
