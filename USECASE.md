# ALLCDS use case

## Executive Summary

ALLCDS helps a signed-in user review microscope images of individual blood cells. The user can start with a patient, find a sample by its collection date, and see how the model classified each image from that sample. Each result stays linked to the original file, so a reviewer can open the image behind a point on the chart.

The main use case is a reviewer working with several cells from one visit and returning later with another sample from the same patient. The report answers two questions: which cells received an ALL prediction, and what share of the analyzed images did they represent? These are image-level findings. Establishing a patient’s diagnosis or response to treatment requires additional clinical evidence.

## Problem analysis

Suppose a reviewer uploads a baseline sample on Friday and receives another set of images the following week. A folder sorted by upload time tells them when files arrived, but it may say little about when the samples were collected. Similar filenames also make it easy to lose track of which image produced a particular score.

A single average can hide important differences within a sample. Two images with HEM scores of 0.10 and 0.90 have an average of 0.50, even though the classifier assigns them different labels. Missing results introduce another ambiguity. If eight images were uploaded and only six were analyzed, the reviewer needs to know which six contributed to the report.

## Solution

1. **Identify the patient.** The reviewer signs in, searches their patient directory, and opens or creates a record. A patient reference and date of birth help distinguish people with similar names.
2. **Record the visit.** The reviewer creates a case such as *Baseline sample*, selects the collection date, and uploads the cell images. Notes and supporting documents provide context for the visit.
3. **Analyze the images.** Each image receives a case-local identifier such as `cell01`. The classifier returns a HEM score between 0 and 1. A score above 0.5 produces the HEM label. A score at or below 0.5 produces the ALL label.
4. **Inspect the result.** The reviewer hovers over a point in the scatter plot to read the cell identifier, score, and class. They can open the matching image, check its original filename, or retry a failed analysis.
5. **Return for follow-up.** The reviewer creates another case under the same patient. The patient history shows the share of images classified as ALL for each visit and links back to the underlying reports.

## Architecture and stack

Django handles sign-in, forms, uploads, and access to patient records. During analysis, TensorFlow/Keras receives a 180 × 180 RGB image and returns a score. When a reviewer reopens the case, Django reads the saved predictions and builds the charts without running inference again.

```mermaid
flowchart LR
    User["Reviewer in browser"] <-->|Forms and reports| App["Django application"]
    App <-->|Patients, cases, scores and file paths| DB[(SQLite)]
    App <-->|Original cell images| Files["Private upload directory"]
    App -->|Cell image| CNN["TensorFlow / Keras CNN"]
    CNN -->|HEM score| App
    App -->|Saved cell results| Charts["pandas + Matplotlib"]
    Charts -->|Score plot and class distribution| App
```

One account can own several patients. Each patient can have several cases, and each case can contain several cell images and documents. Django follows this ownership chain when serving a report, chart, or file, including when someone opens a saved link directly.

## End product

Consider an illustrative case with eight uploaded images. The reviewer sees the following results:

| Case report item | Example result |
|---|---|
| Analysis status | 8 uploaded, 6 analyzed, 2 failed |
| Predicted classes | 4 ALL and 2 HEM |
| Class distribution | 67% ALL and 33% HEM, calculated from the 6 analyzed images |
| Individual result | Hovering over `cell03` shows a HEM score of 0.87 and the HEM label |

From this report, the reviewer can inspect `cell03`, retry the two failed images, or print the current results. Once all eight images have saved scores, the case counts as a completed report on the dashboard. If a later visit shows a different percentage, the reviewer can open both visits to compare their images and sample sizes.

## Problem and design decisions

| Practical issue | Design decision and reason |
|---|---|
| A sample may be uploaded days after collection. | Store the collection date separately from the creation time so the patient history follows the order of sampling. |
| More images may arrive for an existing case. | Continue its cell numbering sequence and retain the original filenames. Earlier reports and file references stay traceable. |
| Some uploads are documents, and some images may fail analysis. | Calculate percentages from successfully classified cells. Show pending and failed counts separately so the denominator is visible. |
| A reviewer may need to revisit a result after the model changes. | Store the score, predicted class, and model version alongside each image. Reopening a report uses those recorded results. |
| Different accounts may use the same installation. | Check ownership on the server for patient records, cases, charts, and downloads. Each reviewer sees the records they created. |
