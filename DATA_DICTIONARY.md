# Data dictionary
- event_date: production observation date.
- batch_id: batch/lot identifier.
- product: product identifier.
- line_id: production line.
- machine_id: machine.
- shift: shift label.
- material_lot: optional material batch.
- units_produced: units inspected/produced, non-negative integer.
- defects: defective units, integer between zero and units_produced.
- defect_type: optional defect category.
- source_label: provenance marker (`synthetic_demo` or `uploaded`).

The current rate assumes defects are defective units, not multiple defect events per unit. If multiple defect events can occur on one unit, the data model and rate denominator must be redesigned.
