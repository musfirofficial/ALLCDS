# ALLCDS

## Classify a cell image

From the repository root, use the project's Python 3.11 environment and the optional CPU inference dependencies.

```sh
uv run --extra inference python inference/classify.py inference/examples/UID_11_10_1_all.bmp
```

Replace the example path with a single BMP, PNG, or JPEG cell image. The command resizes it to 180 × 180 RGB pixels. The SavedModel includes its own pixel rescaling layer. The printed score is for the HEM class. Scores above 0.5 produce HEM and all other scores produce ALL.

The saved model and example image come from the original application on the master branch.

## Evaluate the classifier

Use a held-out dataset whose patients were excluded from training and model selection.
Place images in two folders named `all` and `hem` under the evaluation directory.
Run `uv run --extra inference python inference/evaluate.py /path/to/evaluation`.
The output counts both types of classification error and reports image-level accuracy, sensitivity, and specificity.
Sample images can verify the command. A performance estimate requires independently established labels and split provenance.

## Run the dashboard

Run `uv run --extra inference python allcds/manage.py migrate`, then
`uv run --extra inference python allcds/manage.py runserver`. Sign in to see your dashboard.
A completed case has at least one cell image and a saved score for every image.
Cases with pending or failed images count as awaiting successful analysis. A documents-only case contributes to total cases.
