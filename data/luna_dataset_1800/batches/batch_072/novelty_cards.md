# Batch 072 novelty card

- `b072_val_datetime_business_day_holiday_walk_01` — nearest selected DateTime example: `b062_val_datetime_last_friday_01`, which finds monthly last Fridays across a leap February. This card performs bounded forward business-day scheduling with a fixed holiday set and weekend exclusion, preserving time-of-day while advancing via the pinned timestamp/weekday conversion API. The transition/skip policy is a distinct scheduling workflow, not another month or weekday constant.
