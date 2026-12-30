# Digit model

`train.py` produces `api/sudoku/digits.onnx`, which reads one sudoku cell: empty or 1 to 9, printed or handwritten.

## Train it again

Run this from the repository root. It takes about 30 minutes on a laptop.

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

docker run --rm -v "$PWD:/repo" -v /tmp:/data:ro -w /repo python:3.12-slim sh -c "
  pip install -r api/requirements.txt &&
  pip install -r training/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu &&
  python training/evaluate.py /data/sudoku_dataset /data/typefaces-held-out /data/sudoku_dataset/datasets/v2_test.desc &&
  python training/train.py /data/sudoku_dataset /data/mnist /data/typefaces /data/sudoku_dataset/datasets/v2_train.desc &&
  python training/evaluate.py /data/sudoku_dataset /data/typefaces-held-out /data/sudoku_dataset/datasets/v2_test.desc"

make test-api
```

`evaluate.py` runs before and after the training, so that the two models can be compared. It uses photos and typefaces that are not trained on.

## Data

- [Sudoku Dataset](https://github.com/wichtounet/sudoku_dataset) by Baptiste Wicht and Jean Hennebert, [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Only its 160 training photos are used, so the 40 test photos and the ones in `mixed_natural` and `mixed_incomplete` stay available for measuring.
- [MNIST](https://ossci-datasets.s3.amazonaws.com/mnist/) by Yann LeCun, Corinna Cortes and Christopher Burges.
- The typefaces in `typefaces.txt`, from [Google Fonts](https://github.com/google/fonts). Those in `typefaces-held-out.txt` are only for measuring, and their close relatives (such as Fira Code for Fira Sans) are in neither list.
- A 1 with a long upstroke and a 7 with a bar are drawn by the script, because MNIST has few of them.
