# Digit model

`train.py` produces `api/sudoku/digits.onnx`, which reads one sudoku cell: empty or 1 to 9, printed or handwritten.

## Train it again

Run this from the repository root. It takes about 40 minutes on a laptop.

```bash
git clone --depth 1 https://github.com/wichtounet/sudoku_dataset /tmp/sudoku_dataset

mkdir -p /tmp/mnist
for file in train-images-idx3-ubyte train-labels-idx1-ubyte; do
  curl -fL -o /tmp/mnist/$file.gz https://ossci-datasets.s3.amazonaws.com/mnist/$file.gz
done

fonts=https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317
for list in typefaces typefaces-held-out; do
  mkdir -p /tmp/$list
  while read -r path; do
    curl -gfsSL -o "/tmp/$list/$(basename "$path")" "$fonts/$path"
  done < training/$list.txt
done

docker run --rm -v /tmp:/data python:3.12-slim sh -c "
  pip install huggingface_hub &&
  hf download Lexski/sudoku-image-recognition --repo-type dataset \
    --revision 733559bafd65b5bdb953e07e5c7e06df0b03008d --local-dir /data/scans"

docker run --rm -v "$PWD:/repo" -v /tmp:/data:ro -w /repo python:3.12-slim sh -c "
  pip install -r api/requirements.txt &&
  pip install -r training/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu &&
  python training/evaluate.py /data/sudoku_dataset /data/typefaces-held-out /data/scans/data/val training/newspaper-val.txt &&
  python training/train.py /data/sudoku_dataset /data/mnist /data/typefaces /data/scans/data/train training/newspaper-train.txt &&
  python training/evaluate.py /data/sudoku_dataset /data/typefaces-held-out /data/scans/data/val training/newspaper-val.txt"

make test-api
```

`evaluate.py` runs before and after the training, so that the two models can be compared. It uses photos and typefaces that are not trained on, and imports the photos exactly as the app does.

Chance matters: the same recipe with another `--seed` misread between 21 and 32 cells in the filled in validation photos. Compare recipes by the mean of several seeds.

Choose everything on the validation set. For the final measurement, use `/data/scans/data/test` and `training/newspaper-test.txt`, and only once.

The current `digits.onnx` was trained with `--seed 2` on the lists in this folder, plus 12 photos of filled in puzzles that are not public, each used four times. The commands above therefore do not reproduce it exactly. On six more photos by the same people it misread 6 of 257 handwritten digits, its predecessor 30.

The predecessor was trained on all photos in `newspaper-val.txt`, so do not compare the two on those.

## Data

- [Sudoku Dataset](https://github.com/wichtounet/sudoku_dataset) by Baptiste Wicht and Jean Hennebert, [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Its own split shows some puzzles in both halves, so `newspaper-train.txt`, `newspaper-val.txt` and `newspaper-test.txt` divide the photos by puzzle.
- [Sudoku Image Recognition](https://huggingface.co/datasets/Lexski/sudoku-image-recognition), 1400 labeled screenshots and photos, most of them with pencil notes. A cell with only notes counts as empty. The labels do not tell print from handwriting, so these images only teach the digits. `scans-excluded.txt` lists training images that show a puzzle from `val` or `test`. The dataset is marked CC0, but the images seem to come from many people, so do not copy any into this repository.
- [MNIST](https://ossci-datasets.s3.amazonaws.com/mnist/) by Yann LeCun, Corinna Cortes and Christopher Burges.
- The typefaces in `typefaces.txt`, from [Google Fonts](https://github.com/google/fonts). Those in `typefaces-held-out.txt` are only for measuring, and their close relatives (such as Fira Code for Fira Sans) are in neither list.
- A 1 with a long upstroke and a 7 with a bar are drawn by the script, because MNIST has few of them.
