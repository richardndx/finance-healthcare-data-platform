{% snapshot facility_names %}
{{ config(target_schema=target.schema, unique_key='facility_year_key', strategy='check', check_cols=['facility_name']) }}
select * from {{ ref('facility_year_metadata') }}
{% endsnapshot %}
