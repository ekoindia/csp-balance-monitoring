# Database schema

Generated from current Django model definitions: **52 project tables** across 5 apps, including auto-created many-to-many join tables.
Regenerate with `uv run python scripts/generate_schema_map.py`.
This describes the code schema; the live database reflects only migrations that have been applied.
Django built-ins and dbt-created reporting tables are outside this model list.
Use [the interactive map](database-map.html) to search tables and follow foreign keys.

Money fields use fixed-precision numeric types. Foreign-key arrows point from the local column to the referenced table/column. Nullable reflects the Django model definition.

## CSP core (6 tables)

### `csp_csp` — Csp

| Column | Type | Rules / relationship |
|---|---|---|
| `csp_code` | `varchar(32)` | PK |
| `name` | `varchar(255)` | — |
| `email` | `varchar(255)` | — |
| `mobile` | `varchar(20)` | — |
| `account_count` | `integer` | nullable |
| `zone` | `varchar(100)` | — |
| `tl_name` | `varchar(255)` | — |
| `status` | `varchar(32)` | — |
| `raw_attrs` | `jsonb` | — |
| `first_seen_date` | `date` | nullable |
| `last_seen_date` | `date` | nullable |
| `updated_at` | `timestamptz` | — |

### `csp_dailybalance` — DailyBalance

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `balance_date` | `date` | — |
| `daily_avg_balance` | `numeric(14,2)` | — |
| `account_count` | `integer` | nullable |
| `source` | `varchar(20)` | — |
| `ingested_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `balance_date` (`uniq_csp_balance_date`)

**Indexes**
- `csp`, `balance_date` (`csp_dailyba_csp_id_3a3204_idx`)

### `csp_transaction` — Transaction

| Column | Type | Rules / relationship |
|---|---|---|
| `ref_number` | `varchar(64)` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `txn_datetime` | `timestamptz` | — |
| `txn_date` | `date` | — |
| `txn_type` | `varchar(64)` | — |
| `category` | `varchar(20)` | — |
| `direction` | `varchar(10)` | — |
| `from_account` | `varchar(32)` | — |
| `to_account` | `varchar(32)` | — |
| `amount` | `numeric(14,2)` | — |
| `source_file` | `varchar(255)` | — |
| `ingested_at` | `timestamptz` | — |

**Indexes**
- `csp`, `txn_date` (`csp_transac_csp_id_276029_idx`)

### `csp_monthlysummary` — MonthlySummary

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `month` | `varchar(7)` | — |
| `days_in_month` | `smallint` | — |
| `days_with_data` | `smallint` | — |
| `mtd_mab` | `numeric(14,2)` | — |
| `projected_mab` | `numeric(14,2)` | nullable |
| `slab` | `varchar(4)` | — |
| `projected_slab` | `varchar(4)` | — |
| `incentive_rate_pa` | `numeric(4,2)` | — |
| `projected_incentive_annual` | `numeric(14,2)` | nullable |
| `gap_to_min` | `numeric(14,2)` | — |
| `gap_to_next_slab` | `numeric(14,2)` | nullable |
| `prev_month_mab` | `numeric(14,2)` | nullable |
| `mom_change_abs` | `numeric(14,2)` | nullable |
| `mom_change_pct` | `numeric(6,2)` | nullable |
| `trend_7d_pct` | `numeric(6,2)` | nullable |
| `trend_flag` | `varchar(10)` | — |
| `is_eligible` | `boolean` | — |
| `updated_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `month` (`uniq_csp_month`)

**Indexes**
- `month`, `slab` (`csp_monthly_month_e03739_idx`)

### `csp_dailycspsnapshot` — DailyCspSnapshot

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `business_date` | `date` | — |
| `mtd_avg_so_far` | `numeric(14,2)` | — |
| `days_with_data_mtd` | `smallint` | — |
| `slab` | `varchar(4)` | — |
| `incentive_rate_pa` | `numeric(4,2)` | — |
| `gap_to_min` | `numeric(14,2)` | — |
| `gap_to_next_slab` | `numeric(14,2)` | nullable |
| `is_eligible` | `boolean` | — |
| `data_status` | `varchar(10)` | — |
| `created_at` | `timestamptz` | — |
| `updated_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `business_date` (`uniq_csp_snapshot_date`)

**Indexes**
- `business_date`, `slab` (`csp_dailycs_busines_e1de91_idx`)

### `csp_ingestlog` — IngestLog

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `source` | `varchar(32)` | — |
| `file_name` | `varchar(255)` | — |
| `file_mtime` | `timestamptz` | nullable |
| `source_hash` | `varchar(64)` | — |
| `external_ref` | `varchar(255)` | — |
| `started_at` | `timestamptz` | — |
| `finished_at` | `timestamptz` | nullable |
| `status` | `varchar(20)` | — |
| `rows_read` | `integer` | — |
| `rows_valid` | `integer` | — |
| `rows_rejected` | `integer` | — |
| `rows_duplicate` | `integer` | — |
| `rows_unmapped_csp` | `integer` | — |
| `rows_upserted` | `integer` | — |
| `error_summary` | `text` | — |

**Indexes**
- `source_hash` (`csp_ingestl_source__7780de_idx`)
- `source`, `-started_at` (`idx_ingestlog_src_started`)

## API access (2 tables)

### `api_apiconsumer` — ApiConsumer

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `name` | `varchar(100)` | unique |
| `description` | `varchar(255)` | — |
| `is_active` | `boolean` | — |
| `created_at` | `timestamptz` | — |

### `api_apikey` — ApiKey

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `consumer_id` | `bigint` | FK → `api_apiconsumer.id` (CASCADE) |
| `label` | `varchar(100)` | — |
| `key_prefix` | `varchar(12)` | — |
| `key_hash` | `varchar(128)` | unique |
| `scopes` | `varchar(255)` | — |
| `is_active` | `boolean` | — |
| `created_at` | `timestamptz` | — |
| `last_used_at` | `timestamptz` | nullable |
| `revoked_at` | `timestamptz` | nullable |

**Indexes**
- `key_hash` (`api_apikey_key_has_ce081c_idx`)

## Bankflow (16 tables)

### `bankflow_importrun` — ImportRun

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `started_at` | `timestamptz` | — |
| `finished_at` | `timestamptz` | nullable |
| `source` | `varchar(500)` | — |
| `files_seen` | `integer` | — |
| `files_imported` | `integer` | — |
| `files_duplicate` | `integer` | — |
| `files_quarantined` | `integer` | — |
| `files_failed` | `integer` | — |
| `files_skipped` | `integer` | — |
| `error_summary` | `text` | — |

### `bankflow_statementfile` — StatementFile

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `file_hash` | `varchar(64)` | unique |
| `filename` | `varchar(255)` | — |
| `source_path` | `varchar(1000)` | — |
| `detected_format` | `varchar(32)` | — |
| `byte_size` | `bigint` | — |
| `file_modified_at` | `timestamptz` | nullable |
| `account_masked` | `varchar(32)` | — |
| `account_suffix` | `varchar(16)` | — |
| `statement_start` | `date` | nullable |
| `statement_end` | `date` | nullable |
| `first_row_date` | `date` | nullable |
| `last_row_date` | `date` | nullable |
| `opening_balance` | `numeric(16,2)` | nullable |
| `book_balance` | `numeric(16,2)` | nullable |
| `available_balance` | `numeric(16,2)` | nullable |
| `hold_value` | `numeric(16,2)` | nullable |
| `header` | `jsonb` | — |
| `row_count` | `integer` | — |
| `status` | `varchar(16)` | — |
| `status_reason` | `text` | — |
| `import_run_id` | `bigint` | FK → `bankflow_importrun.id` (SET_NULL); nullable |
| `imported_at` | `timestamptz` | — |
| `last_seen_at` | `timestamptz` | — |
| `seen_count` | `integer` | — |

**Indexes**
- `statement_end` (`bankflow_st_stateme_b212f8_idx`)

### `bankflow_statementreconciliation` — StatementReconciliation

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `statement_id` | `bigint` | FK → `bankflow_statementfile.id` (CASCADE); unique |
| `status` | `varchar(12)` | — |
| `opening_balance` | `numeric(16,2)` | nullable |
| `computed_closing` | `numeric(16,2)` | nullable |
| `last_row_balance` | `numeric(16,2)` | nullable |
| `header_book_balance` | `numeric(16,2)` | nullable |
| `header_gap` | `numeric(16,2)` | nullable |
| `total_debit` | `numeric(16,2)` | — |
| `total_credit` | `numeric(16,2)` | — |
| `rows_parsed` | `integer` | — |
| `malformed_rows` | `integer` | — |
| `running_balance_mismatches` | `integer` | — |
| `first_mismatch_row` | `integer` | nullable |
| `opening_date_matches_start` | `boolean` | nullable |
| `available_equals_book_minus_hold` | `boolean` | nullable |
| `duplicate_ref_groups` | `integer` | — |
| `reversal_candidates` | `integer` | — |
| `overlap_rows` | `integer` | — |
| `conflicting_rows` | `integer` | — |
| `notes` | `jsonb` | — |
| `created_at` | `timestamptz` | — |

### `bankflow_statementtransaction` — StatementTransaction

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `row_key` | `varchar(64)` | unique |
| `first_statement_id` | `bigint` | FK → `bankflow_statementfile.id` (CASCADE) |
| `row_index` | `integer` | — |
| `txn_date` | `date` | — |
| `value_date` | `date` | nullable |
| `branch_code` | `varchar(16)` | — |
| `debit` | `numeric(16,2)` | — |
| `credit` | `numeric(16,2)` | — |
| `balance` | `numeric(16,2)` | — |
| `description_hash` | `varchar(64)` | — |
| `description_redacted` | `text` | — |
| `ref_number` | `varchar(64)` | — |
| `channel_raw` | `varchar(64)` | — |
| `channel_normalized` | `varchar(64)` | — |
| `category` | `varchar(20)` | — |
| `side` | `varchar(8)` | — |
| `ko_raw` | `varchar(32)` | — |
| `is_duplicate_ref` | `boolean` | — |
| `is_reversal_candidate` | `boolean` | — |
| `reversal_reason` | `varchar(64)` | — |

**Indexes**
- `txn_date` (`bankflow_st_txn_dat_62f31c_idx`)
- `ref_number` (`bankflow_st_ref_num_3994f3_idx`)
- `description_hash` (`bankflow_st_descrip_36deea_idx`)
- `txn_date`, `first_statement`, `row_index` (`idx_stmttxn_day_order`)

### `bankflow_coderesolution` — CodeResolution

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `transaction_id` | `bigint` | FK → `bankflow_statementtransaction.id` (CASCADE); unique |
| `status` | `varchar(24)` | — |
| `method` | `varchar(40)` | — |
| `ko_raw` | `varchar(32)` | — |
| `resolved_csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (SET_NULL); nullable |
| `candidate_codes` | `jsonb` | — |
| `resolved_at` | `timestamptz` | — |

### `bankflow_flowaggregate` — FlowAggregate

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `flow_date` | `date` | — |
| `resolution_mode` | `varchar(20)` | — |
| `txn_count` | `integer` | — |
| `credit_count` | `integer` | — |
| `debit_count` | `integer` | — |
| `credit_amount` | `numeric(16,2)` | — |
| `debit_amount` | `numeric(16,2)` | — |
| `by_category` | `jsonb` | — |
| `by_type` | `jsonb` | — |
| `reversal_candidate_amount` | `numeric(16,2)` | — |
| `duplicate_ref_count` | `integer` | — |
| `recon_status` | `varchar(12)` | — |
| `updated_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `flow_date`, `resolution_mode` (`uniq_bankflow_csp_day_mode`)

**Indexes**
- `flow_date`, `resolution_mode` (`bankflow_fl_flow_da_c490c1_idx`)

### `bankflow_unresolvedflowdaily` — UnresolvedFlowDaily

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `flow_date` | `date` | — |
| `status` | `varchar(24)` | — |
| `txn_count` | `integer` | — |
| `credit_amount` | `numeric(16,2)` | — |
| `debit_amount` | `numeric(16,2)` | — |

**Constraints**
- Unique: `flow_date`, `status` (`uniq_bankflow_unres`)

### `bankflow_modelversion` — ModelVersion

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `name` | `varchar(64)` | — |
| `version` | `varchar(32)` | — |
| `definition` | `jsonb` | — |
| `created_at` | `timestamptz` | — |
| `in_registry` | `boolean` | — |
| `stage` | `varchar(12)` | — |
| `live_supported` | `boolean` | — |
| `blocked_reason` | `varchar(200)` | — |
| `description` | `varchar(300)` | — |
| `training_cutoff` | `date` | nullable |

**Constraints**
- Unique: `name`, `version` (`uniq_bankflow_model`)

### `bankflow_evaluationrun` — EvaluationRun

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `target` | `varchar(20)` | — |
| `model_id` | `bigint` | FK → `bankflow_modelversion.id` (SET_NULL); nullable |
| `status` | `varchar(24)` | — |
| `outcome_detail` | `varchar(200)` | — |
| `config` | `jsonb` | — |
| `n_events` | `integer` | — |
| `n_test_events` | `integer` | — |
| `n_observations` | `integer` | — |
| `train_period` | `varchar(64)` | — |
| `test_period` | `varchar(64)` | — |
| `metrics` | `jsonb` | — |
| `notes` | `jsonb` | — |
| `created_at` | `timestamptz` | — |

### `bankflow_predictionrecord` — PredictionRecord

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `run_id` | `bigint` | FK → `bankflow_evaluationrun.id` (CASCADE) |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `event_date` | `date` | — |
| `previous_date` | `date` | — |
| `horizon_days` | `smallint` | — |
| `observed_previous` | `numeric(16,2)` | — |
| `observed_new` | `numeric(16,2)` | — |
| `predicted_baseline` | `numeric(16,2)` | — |
| `predicted_model` | `numeric(16,2)` | — |
| `flow_per_account` | `numeric(16,2)` | nullable |
| `account_count_changed` | `boolean` | — |

**Indexes**
- `run`, `event_date` (`bankflow_pr_run_id_7ba516_idx`)

### `bankflow_hypothesisrun` — HypothesisRun

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `status` | `varchar(24)` | — |
| `detail` | `varchar(300)` | — |
| `n_pairs` | `integer` | — |
| `n_events` | `integer` | — |
| `metrics` | `jsonb` | — |
| `config` | `jsonb` | — |
| `selected_method` | `varchar(32)` | — |
| `parameters` | `jsonb` | — |
| `created_at` | `timestamptz` | — |

### `bankflow_accountcountobservation` — AccountCountObservation

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `source` | `varchar(16)` | — |
| `account_count` | `integer` | — |
| `observed_at` | `timestamptz` | — |
| `snapshot_date` | `date` | — |

**Constraints**
- Unique: `csp`, `source`, `observed_at` (`uniq_bankflow_acct_obs`)

**Indexes**
- `csp`, `source`, `-observed_at` (`bankflow_ac_csp_id_69e207_idx`)

### `bankflow_pmjdymonthly` — PmjdyMonthly

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `month` | `varchar(7)` | — |
| `mtd` | `integer` | nullable |
| `ftd` | `integer` | nullable |
| `target` | `integer` | nullable |
| `observed_at` | `timestamptz` | — |
| `snapshot_date` | `date` | — |

**Constraints**
- Unique: `csp`, `month`, `observed_at` (`uniq_bankflow_pmjdy_monthly`)

**Indexes**
- `csp`, `month`, `-observed_at` (`bankflow_pm_csp_id_d171f9_idx`)

### `bankflow_baselinesnapshot` — BaselineSnapshot

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `snapshot_date` | `date` | — |
| `avg_balance` | `numeric(16,2)` | — |
| `account_count` | `integer` | nullable |
| `captured_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `snapshot_date` (`uniq_bankflow_baseline`)

**Indexes**
- `snapshot_date` (`bankflow_ba_snapsho_cbaacc_idx`)

### `bankflow_dailyestimate` — DailyEstimate

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `estimate_date` | `date` | — |
| `method` | `varchar(32)` | — |
| `status` | `varchar(24)` | — |
| `reason_code` | `varchar(48)` | — |
| `baseline_value` | `numeric(16,2)` | nullable |
| `baseline_date` | `date` | nullable |
| `last_seen_date` | `date` | nullable |
| `estimated_value` | `numeric(16,2)` | nullable |
| `estimated_delta` | `numeric(16,2)` | nullable |
| `baseline_account_count` | `integer` | nullable |
| `current_account_count` | `integer` | nullable |
| `account_count_change` | `integer` | nullable |
| `flow_net` | `numeric(16,2)` | nullable |
| `flow_coverage` | `double precision` | nullable |
| `expected_error_pct` | `double precision` | nullable |
| `error_basis` | `varchar(200)` | — |
| `hypothesis_run_id` | `bigint` | FK → `bankflow_hypothesisrun.id` (SET_NULL); nullable |
| `estimated_combined` | `numeric(16,2)` | nullable |
| `net_movement` | `numeric(16,2)` | nullable |
| `eligible_deposits` | `numeric(16,2)` | nullable |
| `eligible_withdrawals` | `numeric(16,2)` | nullable |
| `is_final` | `boolean` | — |
| `details` | `jsonb` | — |
| `calculated_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `estimate_date` (`uniq_bankflow_estimate`)

**Indexes**
- `estimate_date`, `status` (`bankflow_da_estimat_f4f4bf_idx`)

### `bankflow_estimatecorrection` — EstimateCorrection

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `baseline_date` | `date` | — |
| `from_date` | `date` | — |
| `to_date` | `date` | — |
| `reason` | `text` | — |
| `actor` | `varchar(150)` | — |
| `requested_at` | `timestamptz` | — |
| `outcome` | `varchar(12)` | — |
| `affected_dates` | `jsonb` | — |
| `superseded` | `jsonb` | — |
| `summary` | `jsonb` | — |

**Indexes**
- `csp`, `-requested_at` (`bankflow_es_csp_id_d224b5_idx`)

## Learning loop (6 tables)

### `learning_liveprediction` — LivePrediction

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (PROTECT) |
| `model_id` | `bigint` | FK → `bankflow_modelversion.id` (PROTECT) |
| `estimate_date` | `date` | — |
| `created_at` | `timestamptz` | — |
| `horizon` | `varchar(40)` | — |
| `period_start` | `date` | — |
| `period_end` | `date` | — |
| `baseline_value` | `numeric(16,2)` | — |
| `baseline_first_seen` | `date` | — |
| `baseline_last_seen` | `date` | nullable |
| `baseline_account_count` | `integer` | nullable |
| `account_count` | `integer` | nullable |
| `pmjdy_account_count` | `integer` | nullable |
| `pmjdy_snapshot_at` | `timestamptz` | nullable |
| `flow_deposits` | `numeric(16,2)` | — |
| `flow_withdrawals` | `numeric(16,2)` | — |
| `net_customer_movement` | `numeric(16,2)` | — |
| `flow_coverage` | `double precision` | nullable |
| `predicted_value` | `numeric(16,2)` | — |
| `predicted_combined` | `numeric(16,2)` | nullable |
| `carry_forward_value` | `numeric(16,2)` | — |
| `confidence_status` | `varchar(24)` | — |
| `confidence_reason` | `varchar(300)` | — |
| `statement_state` | `varchar(12)` | — |
| `methodology` | `text` | — |
| `inputs` | `jsonb` | — |

**Constraints**
- Unique: `csp`, `estimate_date`, `model` (`uniq_learning_prediction`)

**Indexes**
- `csp`, `baseline_first_seen` (`learning_li_csp_id_60af12_idx`)
- `estimate_date` (`learning_li_estimat_136e31_idx`)

### `learning_predictionoutcome` — PredictionOutcome

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `prediction_id` | `bigint` | FK → `learning_liveprediction.id` (PROTECT); unique |
| `actual_value` | `numeric(16,2)` | — |
| `actual_first_seen` | `date` | — |
| `actual_account_count` | `integer` | nullable |
| `horizon_days` | `smallint` | — |
| `evaluated_at` | `timestamptz` | — |
| `error_amount` | `numeric(16,2)` | — |
| `abs_error` | `numeric(16,2)` | — |
| `pct_error` | `double precision` | nullable |
| `direction` | `varchar(6)` | — |
| `carry_forward_error` | `numeric(16,2)` | — |
| `quality` | `varchar(20)` | — |
| `quality_detail` | `jsonb` | — |

**Indexes**
- `actual_first_seen` (`learning_pr_actual__23f209_idx`)
- `quality` (`learning_pr_quality_ffc3f4_idx`)

### `learning_predictionfeedback` — PredictionFeedback

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `prediction_id` | `bigint` | FK → `learning_liveprediction.id` (PROTECT) |
| `submitted_by` | `varchar(150)` | — |
| `submitted_at` | `timestamptz` | — |
| `verdict` | `varchar(12)` | — |
| `reason` | `varchar(24)` | — |
| `note` | `varchar(500)` | — |
| `status` | `varchar(10)` | — |
| `resolved_by` | `varchar(150)` | — |
| `resolved_at` | `timestamptz` | nullable |
| `resolution_note` | `varchar(500)` | — |

**Indexes**
- `status`, `-submitted_at` (`learning_pr_status_f24693_idx`)

### `learning_feedbackevent` — FeedbackEvent

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `feedback_id` | `bigint` | FK → `learning_predictionfeedback.id` (PROTECT) |
| `at` | `timestamptz` | — |
| `actor` | `varchar(150)` | — |
| `action` | `varchar(20)` | — |
| `from_status` | `varchar(10)` | — |
| `to_status` | `varchar(10)` | — |
| `note` | `varchar(500)` | — |

### `learning_candidateevaluation` — CandidateEvaluation

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `model_id` | `bigint` | FK → `bankflow_modelversion.id` (PROTECT) |
| `created_at` | `timestamptz` | — |
| `verdict` | `varchar(24)` | — |
| `detail` | `varchar(400)` | — |
| `holdout_from` | `date` | nullable |
| `training_cutoff` | `date` | nullable |
| `n_pairs` | `integer` | — |
| `n_events` | `integer` | — |
| `n_cycles` | `integer` | — |
| `metrics` | `jsonb` | — |
| `criteria` | `jsonb` | — |
| `limitations` | `jsonb` | — |

**Indexes**
- `model`, `-created_at` (`learning_ca_model_i_3c7a76_idx`)

### `learning_modelevent` — ModelEvent

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `model_id` | `bigint` | FK → `bankflow_modelversion.id` (PROTECT) |
| `kind` | `varchar(12)` | — |
| `at` | `timestamptz` | — |
| `actor` | `varchar(150)` | — |
| `reason` | `text` | — |
| `previous_id` | `bigint` | FK → `bankflow_modelversion.id` (PROTECT); nullable |
| `evaluation_id` | `bigint` | FK → `learning_candidateevaluation.id` (PROTECT); nullable |
| `snapshot` | `jsonb` | — |

## Agent harness (22 tables)

### `autopilot_insight` — Insight

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `month` | `varchar(7)` | — |
| `headline` | `varchar(255)` | — |
| `body` | `text` | — |
| `model_used` | `varchar(100)` | — |
| `generated_at` | `timestamptz` | — |

### `autopilot_prioritycall` — PriorityCall

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `month` | `varchar(7)` | — |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `rank` | `smallint` | — |
| `reason` | `varchar(500)` | — |
| `signals_used` | `jsonb` | — |
| `generated_at` | `timestamptz` | — |

**Constraints**
- Unique: `csp`, `month` (`uniq_priority_call_csp_month`)

### `autopilot_anomalyflag` — AnomalyFlag

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `ingest_log_id` | `bigint` | FK → `csp_ingestlog.id` (CASCADE) |
| `severity` | `varchar(10)` | — |
| `description` | `text` | — |
| `raw_context` | `jsonb` | — |
| `generated_at` | `timestamptz` | — |
| `reviewed_at` | `timestamptz` | nullable |
| `reviewed_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |

### `autopilot_reviewedingestrun` — ReviewedIngestRun

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `ingest_log_id` | `bigint` | FK → `csp_ingestlog.id` (CASCADE); unique |
| `reviewed_at` | `timestamptz` | — |

### `autopilot_agentinteraction` — AgentInteraction

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `purpose` | `varchar(60)` | — |
| `model` | `varchar(100)` | — |
| `outcome` | `varchar(12)` | — |
| `system_prompt` | `text` | — |
| `context` | `text` | — |
| `raw_output` | `text` | — |
| `error` | `varchar(300)` | — |
| `prompt_tokens` | `integer` | nullable |
| `completion_tokens` | `integer` | nullable |
| `finish_reason` | `varchar(30)` | — |
| `latency_ms` | `integer` | — |
| `created_at` | `timestamptz` | — |

### `autopilot_draftmessage` — DraftMessage

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE) |
| `channel` | `varchar(10)` | — |
| `text` | `text` | — |
| `status` | `varchar(10)` | — |
| `generated_at` | `timestamptz` | — |
| `reviewed_at` | `timestamptz` | nullable |
| `reviewed_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `interaction_id` | `bigint` | FK → `autopilot_agentinteraction.id` (SET_NULL); nullable |
| `original_text` | `text` | — |
| `context` | `jsonb` | — |
| `edit_distance` | `integer` | nullable |
| `edited_at` | `timestamptz` | nullable |

### `autopilot_agenttask` — AgentTask

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `description` | `varchar(255)` | — |
| `status` | `varchar(20)` | — |
| `parent_task_id` | `bigint` | FK → `autopilot_agenttask.id` (SET_NULL); nullable |
| `created_at` | `timestamptz` | — |
| `finished_at` | `timestamptz` | nullable |
| `final_status` | `varchar(255)` | — |
| `memory_context` | `jsonb` | — |
| `knowledge_context` | `jsonb` | — |
| `context_snapshot` | `jsonb` | — |

### `autopilot_agentrun` — AgentRun

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `agent_name` | `varchar(100)` | — |
| `task_fk_id` | `bigint` | FK → `autopilot_agenttask.id` (CASCADE); nullable |
| `task` | `varchar(255)` | — |
| `status` | `varchar(20)` | — |
| `started_at` | `timestamptz` | — |
| `finished_at` | `timestamptz` | nullable |
| `observation` | `jsonb` | — |
| `tools_used` | `jsonb` | — |
| `reasoning_summary` | `text` | — |
| `action_plan` | `text` | — |
| `final_status` | `varchar(255)` | — |
| `error_message` | `text` | — |

### `autopilot_agentfinding` — AgentFinding

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `task_id` | `bigint` | FK → `autopilot_agenttask.id` (CASCADE) |
| `source_agent` | `varchar(100)` | — |
| `target_agent` | `varchar(100)` | — |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (SET_NULL); nullable |
| `finding_type` | `varchar(100)` | — |
| `evidence` | `jsonb` | — |
| `source` | `varchar(200)` | — |
| `data_timestamp` | `timestamptz` | nullable |
| `verification_status` | `varchar(20)` | — |
| `created_at` | `timestamptz` | — |

### `autopilot_agentmessage` — AgentMessage

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `task_id` | `bigint` | FK → `autopilot_agenttask.id` (CASCADE) |
| `from_agent` | `varchar(100)` | — |
| `to_agent` | `varchar(100)` | — |
| `payload` | `jsonb` | — |
| `created_at` | `timestamptz` | — |

### `autopilot_agentverification` — AgentVerification

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `finding_id` | `bigint` | FK → `autopilot_agentfinding.id` (CASCADE) |
| `verifier_agent` | `varchar(100)` | — |
| `result` | `varchar(20)` | — |
| `reasoning` | `text` | — |
| `verified_at` | `timestamptz` | — |

### `autopilot_agentaction` — AgentAction

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `run_id` | `bigint` | FK → `autopilot_agentrun.id` (CASCADE) |
| `finding_id` | `bigint` | FK → `autopilot_agentfinding.id` (SET_NULL); nullable |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (SET_NULL); nullable |
| `action_type` | `varchar(20)` | — |
| `description` | `text` | — |
| `status` | `varchar(20)` | — |
| `draft_message_id` | `bigint` | FK → `autopilot_draftmessage.id` (SET_NULL); nullable |
| `created_at` | `timestamptz` | — |
| `verified_at` | `timestamptz` | nullable |
| `verification_result` | `text` | — |

### `autopilot_agenttoolcall` — AgentToolCall

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `run_id` | `bigint` | FK → `autopilot_agentrun.id` (CASCADE) |
| `tool_name` | `varchar(100)` | — |
| `called_at` | `timestamptz` | — |
| `success` | `boolean` | — |
| `summary` | `varchar(255)` | — |

### `autopilot_agentguardrailevent` — AgentGuardrailEvent

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `run_id` | `bigint` | FK → `autopilot_agentrun.id` (SET_NULL); nullable |
| `interaction_id` | `bigint` | FK → `autopilot_agentinteraction.id` (SET_NULL); nullable |
| `source` | `varchar(30)` | — |
| `candidate_index` | `smallint` | — |
| `csp_code` | `varchar(32)` | — |
| `decision` | `varchar(8)` | — |
| `reasons` | `jsonb` | — |
| `checks` | `jsonb` | — |
| `content_sha256` | `varchar(64)` | — |
| `created_at` | `timestamptz` | — |

### `autopilot_agentmemory` — AgentMemory

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `scope` | `varchar(12)` | — |
| `csp_id` | `varchar(32)` | FK → `csp_csp.csp_code` (CASCADE); nullable |
| `kind` | `varchar(24)` | — |
| `title` | `varchar(200)` | — |
| `content` | `text` | — |
| `source` | `varchar(200)` | — |
| `source_ref` | `varchar(255)` | — |
| `status` | `varchar(10)` | — |
| `expires_at` | `timestamptz` | nullable |
| `created_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `created_at` | `timestamptz` | — |
| `approved_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `approved_at` | `timestamptz` | nullable |
| `archived_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `archived_at` | `timestamptz` | nullable |

**Indexes**
- `status`, `scope` (`agentmemory_status_scope_idx`)

### `autopilot_knowledgedocument` — KnowledgeDocument

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `title` | `varchar(200)` | — |
| `category` | `varchar(20)` | — |
| `source` | `varchar(200)` | — |
| `source_reference` | `varchar(500)` | — |
| `version_label` | `varchar(80)` | — |
| `original_filename` | `varchar(255)` | — |
| `file_type` | `varchar(10)` | — |
| `content_hash` | `varchar(64)` | — |
| `content_text` | `text` | — |
| `effective_from` | `date` | nullable |
| `effective_until` | `date` | nullable |
| `status` | `varchar(10)` | — |
| `created_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `created_at` | `timestamptz` | — |
| `approved_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `approved_at` | `timestamptz` | nullable |
| `archived_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `archived_at` | `timestamptz` | nullable |

**Indexes**
- `status`, `category` (`knowledge_status_category_idx`)

### `autopilot_knowledgechunk` — KnowledgeChunk

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `document_id` | `bigint` | FK → `autopilot_knowledgedocument.id` (CASCADE) |
| `sequence` | `integer` | — |
| `heading` | `varchar(255)` | — |
| `page_number` | `integer` | nullable |
| `content` | `text` | — |

**Constraints**
- Unique: `document`, `sequence` (`uniq_knowledge_chunk_order`)

**Indexes**
- `document`, `page_number` (`knowledge_chunk_location_idx`)

### `autopilot_knowledgeevalcase_expected_documents` — KnowledgeEvalCase_expected_documents

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `knowledgeevalcase_id` | `bigint` | FK → `autopilot_knowledgeevalcase.id` (CASCADE) |
| `knowledgedocument_id` | `bigint` | FK → `autopilot_knowledgedocument.id` (CASCADE) |

### `autopilot_knowledgeevalcase` — KnowledgeEvalCase

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `title` | `varchar(160)` | — |
| `query` | `varchar(500)` | — |
| `category` | `varchar(20)` | — |
| `top_k` | `smallint` | — |
| `active` | `boolean` | — |
| `notes` | `varchar(500)` | — |
| `created_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `created_at` | `timestamptz` | — |

### `autopilot_knowledgeevalrun` — KnowledgeEvalRun

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `status` | `varchar(12)` | — |
| `started_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `started_at` | `timestamptz` | — |
| `finished_at` | `timestamptz` | nullable |
| `case_count` | `integer` | — |
| `passed_count` | `integer` | — |
| `mean_precision` | `double precision` | nullable |
| `mean_recall` | `double precision` | nullable |
| `mean_f1` | `double precision` | nullable |
| `error` | `varchar(500)` | — |

### `autopilot_knowledgeevalresult` — KnowledgeEvalResult

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `run_id` | `bigint` | FK → `autopilot_knowledgeevalrun.id` (CASCADE) |
| `case_id` | `bigint` | FK → `autopilot_knowledgeevalcase.id` (SET_NULL); nullable |
| `case_title` | `varchar(160)` | — |
| `query` | `varchar(500)` | — |
| `expected_document_ids` | `jsonb` | — |
| `expected_sources` | `jsonb` | — |
| `retrieved_documents` | `jsonb` | — |
| `relevant_retrieved` | `integer` | — |
| `precision` | `double precision` | nullable |
| `recall` | `double precision` | nullable |
| `f1` | `double precision` | nullable |
| `passed` | `boolean` | — |
| `error` | `varchar(500)` | — |

### `autopilot_agentgovernancerecord` — AgentGovernanceRecord

| Column | Type | Rules / relationship |
|---|---|---|
| `id` | `bigint` | PK |
| `name` | `varchar(200)` | — |
| `version_label` | `varchar(40)` | — |
| `ai_system` | `varchar(24)` | — |
| `risk_tier` | `varchar(10)` | — |
| `purpose` | `text` | — |
| `owner_team` | `varchar(120)` | — |
| `data_categories` | `text` | — |
| `excluded_data` | `text` | — |
| `permitted_tools` | `jsonb` | — |
| `output_limits` | `text` | — |
| `human_oversight` | `text` | — |
| `review_due` | `date` | — |
| `status` | `varchar(12)` | — |
| `created_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `created_at` | `timestamptz` | — |
| `approved_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `approved_at` | `timestamptz` | nullable |
| `retired_by_id` | `integer` | FK → `auth_user.id` (SET_NULL); nullable |
| `retired_at` | `timestamptz` | nullable |

**Constraints**
- Unique: `name`, `version_label` (`uniq_agent_governance_version`)
