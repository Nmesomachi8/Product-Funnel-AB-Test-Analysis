-- 04_experiment_results.sql  (PostgreSQL)
-- A/B test headline: paid conversion within 14 days by variant.
-- Statistical testing (z-test, CI) is done in Python - see notebook.
-- Tables: experiment_assignments joined to funnel_user_level on user_id.

SELECT
    a.variant,
    COUNT(*)                                                   AS users,
    SUM(f.reached_activated)                                   AS activated,
    ROUND(100.0 * AVG(f.reached_activated), 2)                 AS activation_rate_pct,
    SUM(f.reached_paid_conversion)                             AS paid_conversions,
    ROUND(100.0 * AVG(f.reached_paid_conversion), 2)           AS paid_conversion_rate_pct
FROM experiment_assignments a
JOIN funnel_user_level f ON f.user_id = a.user_id
GROUP BY a.variant
ORDER BY a.variant;

-- Sample-ratio check: arms should be ~50/50 (formal SRM test in Python)
SELECT variant, COUNT(*) AS users,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_experiment
FROM experiment_assignments
GROUP BY variant
ORDER BY variant;

-- Exploratory segment check: paid conversion by variant and device
SELECT
    f.device,
    a.variant,
    COUNT(*)                                                   AS users,
    ROUND(100.0 * AVG(f.reached_paid_conversion), 2)           AS paid_conversion_rate_pct
FROM experiment_assignments a
JOIN funnel_user_level f ON f.user_id = a.user_id
GROUP BY f.device, a.variant
ORDER BY f.device, a.variant;
