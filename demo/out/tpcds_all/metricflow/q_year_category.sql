⠋ Initiating query…⠙ Initiating query…
ERROR: Got error(s) during query resolution.

Error #1:
  Message:

    The given input does not match any of the available group-by-items for
    SimpleMetric('employees'). Common issues are:

      * Incorrect names.
      * No valid join paths exist from the measure to the group-by-item.
        (fan-out join support is pending).
      * There are multiple matching join paths.
        (disambiguation support is pending).

    Suggestions:
      ['store__rs_time__day', 'metric_time__day', 'store__s_state', 'store']

  Query Input:

    date_dim__d_year

  Issue Location:

    [Resolve Query(['productivity'])]
      -> [Resolve ComplexMetric('productivity')]
        -> [Resolve SimpleMetric('employees')]

Error #2:
  Message:

    The given input does not match any of the available group-by-items for
    SimpleMetric('employees'). Common issues are:

      * Incorrect names.
      * No valid join paths exist from the measure to the group-by-item.
        (fan-out join support is pending).
      * There are multiple matching join paths.
        (disambiguation support is pending).

    Suggestions:
      ['store__s_state', 'store__rs_time__day', 'metric_time__day', 'store']

  Query Input:

    item__i_category

  Issue Location:

    [Resolve Query(['productivity'])]
      -> [Resolve ComplexMetric('productivity')]
        -> [Resolve SimpleMetric('employees')]

Log File:: /opt/bonview/eswc/repo/demo/out/tpcds_all/metricflow/logs/metricflow.log
Artifact Path: /opt/bonview/eswc/repo/demo/out/tpcds_all/metricflow/target/semantic_manifest.json
Artifact Modified Time: 2026-12-10T21:25:08.091037

If you think you found a bug, please report it here:
    https://github.com/dbt-labs/metricflow/issues

