import { fitWithin, shrinkPhoto } from './shrinkPhoto';

test('scales the longest side down and keeps the proportions', () => {
  expect(fitWithin(4000, 3000, 1600)).toEqual({ width: 1600, height: 1200 });
  expect(fitWithin(3000, 4000, 1600)).toEqual({ width: 1200, height: 1600 });
});

test('never enlarges a small photo', () => {
  expect(fitWithin(800, 600, 1600)).toEqual({ width: 800, height: 600 });
});

test('uploads the original when the browser cannot decode the photo', async () => {
  vi.stubGlobal('createImageBitmap', async () => { throw new Error('unsupported'); });
  const file = new File(['heic'], 'photo.heic');
  expect(await shrinkPhoto(file)).toBe(file);
  vi.unstubAllGlobals();
});
