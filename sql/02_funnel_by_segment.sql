-- 02_funnel_by_segment.sql  (PostgreSQL)
-- Activation and paid conversion by acquisition channel and by device.
-- Table: funnel_user_level (one row per user, reached_* flags are 0/1)

-- By channel
SELECT
    channel,
    COUNT(*)                                                   AS signups,
    SUM(reached_activated)                                     AS activated,
    ROUND(100.0 * AVG(reached_activated), 1)                   AS activation_rate_pct,
    SUM(reached_paid_conversion)                               AS paid,
    ROUND(100.0 * AVG(reached_paid_conversion), 1)             AS paid_rate_pct,
    ROUND(AVG(revenue_net_14d_usd), 2)                         AS revenue_per_signup_usd
FROM funnel_user_level
GROUP BY channel
ORDER BY paid_rate_pct DESC;

-- By device
SELECT
    device,
    COUNT(*)                                                   AS signups,
    SUM(reached_activated)                                     AS activated,
    ROUND(100.0 * AVG(reached_activated), 1)                   AS activation_rate_pct,
    SUM(reached_paid_conversion)                               AS paid,
    ROUND(100.0 * AVG(reached_paid_conversion), 1)             AS paid_rate_pct,
    ROUND(AVG(revenue_net_14d_usd), 2)                         AS revenue_per_signup_usd
FROM funnel_user_level
GROUP BY device
ORDER BY paid_rate_pct DESC;
