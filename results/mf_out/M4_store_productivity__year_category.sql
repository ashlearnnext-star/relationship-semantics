⠋ Initiating query…⠙ Initiating query…
ERROR: Got error(s) during query resolution.

Error #1:
  Message:

    The given input does not match any of the available group-by-items for
    SimpleMetric('store_employees'). Common issues are:

      * Incorrect names.
      * No valid join paths exist from the measure to the group-by-item.
        (fan-out join support is pending).
      * There are multiple matching join paths.
        (disambiguation support is pending).

    Suggestions:
      ['metric_time__day', 'store__s_rec_start_date__day', 'store__s_state', 'store']

  Query Input:

    date_key__d_year

  Issue Location:

    [Resolve Query(['store_productivity'])]
      -> [Resolve ComplexMetric('store_productivity')]
        -> [Resolve SimpleMetric('store_employees')]

Error #2:
  Message:

    The given input does not match any of the available group-by-items for
    SimpleMetric('store_employees'). Common issues are:

      * Incorrect names.
      * No valid join paths exist from the measure to the group-by-item.
        (fan-out join support is pending).
      * There are multiple matching join paths.
        (disambiguation support is pending).

    Suggestions:
      ['store__s_state', 'store__s_rec_start_date__day', 'metric_time__day', 'store']

  Query Input:

    item__i_category

  Issue Location:

    [Resolve Query(['store_productivity'])]
      -> [Resolve ComplexMetric('store_productivity')]
        -> [Resolve SimpleMetric('store_employees')]

Log File:: ./mf/logs/metricflow.log
Artifact Path: ./mf/target/semantic_manifest.json
Artifact Modified Time: 2026-12-10T01:03:10.830229

If you think you found a bug, please report it here:
    https://github.com/dbt-labs/metricflow/issues

