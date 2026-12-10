<h1 align='center'>Acute lymphoblastic leukemia Diagnosis System (ALLCDS)</h1>

ALLCDS is a local workspace for reviewing microscope images of blood cells. You can open a case for a patient, upload a set of images, and see how the model classified each cell. Each visit has its own report, so you can return to an earlier sample and inspect the images behind its results.

<p align="center">
  <a href="YOUR_FULL_VIDEO_LINK" target="_blank">
    <img src="https://github.com/user-attachments/assets/f402bef6-d91a-4ad7-9319-0eeb94d03fa3" alt="App Demo Preview" />
  </a>
  <br>
  <em>▶️ <a href="https://github.com/user-attachments/assets/ba6e21a2-15cc-4800-93c8-b910e865de62" target="_blank">Click preview to watch the full 45s HD walkthrough</a></em>
</p>

## Run it locally

Use Python 3.11 and uv. From the repository root, run these commands to create the SQLite tables and start Django with the CPU version of TensorFlow.

```sh
uv run --python 3.11 --extra inference python allcds/manage.py migrate
uv run --python 3.11 --extra inference python allcds/manage.py runserver
```

Open [ALLCDS on localhost](http://127.0.0.1:8000/) and create an account. Each account has its own patients, cases, and files.

## Try a case

1. Open **Patients**, add a fictional patient, and select their name.
2. Choose **New case**, give the visit a name, and select the date the sample was collected.
3. Select one or more files under **Images** and click **Create case**. For a first run, use [this sample cell](inference/examples/UID_11_10_1_all.bmp). You can also attach supporting documents.
4. Open the report. Cells are numbered in upload order, starting at `cell01` for each case. Hover over a dot in the score plot to see its cell number, predicted class, and score. The adjacent chart shows the percentage of analyzed images in each class.

The model gives each image a HEM score between 0 and 1. A score above 0.5 gives the HEM label. A score at or below 0.5 gives the ALL label. The patient history shows how the share of submitted images classified as ALL varies between visits. These are image-level predictions. Clinical interpretation requires separate evidence.

## Work with the model

To classify a single image from the terminal, run:

```sh
uv run --extra inference python inference/classify.py inference/examples/UID_11_10_1_all.bmp
```

The classifier resizes the image to 180 × 180 RGB pixels and loads the bundled Keras model. To evaluate it, put independently labeled images from held-out patients in two folders named `all/` and `hem/` under one directory. The evaluation command reports a confusion matrix, accuracy, sensitivity, and specificity.

```sh
uv run --extra inference python inference/evaluate.py /path/to/evaluation
```

## Storage and tests

Back up `allcds/db.sqlite3` and `allcds/private_uploads/` together. SQLite holds the patient and case records, scores, file paths, and supporting documents. The uploads directory holds the cell images. Django checks ownership when serving a case or file.

Run the Django tests from the directory containing `manage.py`:

```sh
cd allcds
uv run python manage.py test
```

For a short overview of the workflow and architecture, see [the use case](USECASE.md).
