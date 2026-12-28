# Digit model

`train.py` produces `api/sudoku/digits.onnx`, which reads one sudoku cell: empty or 1 to 9, printed or handwritten.

## Train it again

Run this from the repository root. It takes about 15 minutes on a laptop.

```bash
git clone --depth 1 https://github.com/wichtounet/sudoku_dataset /tmp/sudoku_dataset

mkdir -p /tmp/mnist
for file in train-images-idx3-ubyte train-labels-idx1-ubyte; do
  curl -fL -o /tmp/mnist/$file.gz https://ossci-datasets.s3.amazonaws.com/mnist/$file.gz
done

docker run --rm -v "$PWD:/repo" -v /tmp/sudoku_dataset:/dataset:ro -v /tmp/mnist:/mnist:ro -w /repo python:3.12-slim sh -c "
  pip install -r api/requirements.txt &&
  pip install -r training/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu &&
  python training/train.py /dataset /mnist /dataset/datasets/v2_train.desc"

make test-api
```

## Data

- [Sudoku Dataset](https://github.com/wichtounet/sudoku_dataset) by Baptiste Wicht and Jean Hennebert, [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Only its 160 training photos are used, so the 40 test photos and the ones in `mixed_natural` and `mixed_incomplete` stay available for measuring.
- [MNIST](https://ossci-datasets.s3.amazonaws.com/mnist/) by Yann LeCun, Corinna Cortes and Christopher Burges.
- A 1 with a long upstroke and a 7 with a bar are drawn by the script, because MNIST has few of them.
