-- 03_cohort_activation.sql  (PostgreSQL)
-- Monthly signup cohorts: activation and paid conversion within 14 days.
-- June cohort only includes signups to 16 Jun so every user has a full window.

SELECT
    DATE_TRUNC('month', signup_date)::date                     AS cohort_month,
    COUNT(*)                                                   AS signups,
    SUM(reached_activated)                                     AS activated,
    ROUND(100.0 * AVG(reached_activated), 1)                   AS activation_rate_pct,
    SUM(reached_paid_conversion)                               AS paid,
    ROUND(100.0 * AVG(reached_paid_conversion), 1)             AS paid_rate_pct
FROM funnel_user_level
GROUP BY DATE_TRUNC('month', signup_date)
ORDER BY cohort_month;
