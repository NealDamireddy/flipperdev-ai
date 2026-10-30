# Batch 062 novelty card

## b062_val_datetime_last_friday_01
- Closest selected examples: `b039_val_datetime_02` (monthly fixed-day clamping), `b039_val_datetime_01` and `b041_val_datetime_01` (weekday schedules), and `b043_val_datetime_01` (inclusive timestamp range).
- New behavior: calculate the last Friday on or before each month end for a recurring monthly schedule, using source-derived month lengths and weekday conversions.
- Distinction: this is a backward weekday search from variable month ends, not fixed-day clamping, strict-next weekday search, daily filtering, or bounded-range iteration. The fixtures span leap February and a month ending Friday.
- Oracle: fixed Gregorian results Jan 28, Feb 25, Mar 31, and Apr 28, 2028; independently derived with Python's calendar/date implementation.
