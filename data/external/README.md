# External Manufacturing Dataset

## Steel Plates Faults

Source: UCI Machine Learning Repository  
Dataset ID: 198  
Repository: https://archive.ics.uci.edu/dataset/198/steel+plates+faults  
DOI: https://doi.org/10.24432/C5J88N

This dataset contains 1,941 steel-plate observations, 27 input
features, and seven defect categories.

The original seven binary target columns were converted into
one `defect_type` column after verifying that every observation
has exactly one positive target label.

## Files

- `steel_plates_faults.csv`: Features and multiclass target.
- `steel_plates_faults_metadata.json`: Source and validation metadata.

## Limitations

This is historical defect-classification data. It does not contain
production timestamps, intervention records, or live factory readings.
It must not be used as evidence of temporal drift or CAPA effectiveness.
