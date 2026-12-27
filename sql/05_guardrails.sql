-- 05_guardrails.sql  (PostgreSQL)
-- Guardrail metrics by variant: refunds, revenue per user, time to activate.
-- A conversion win is not a win if refunds spike or revenue per user falls.

SELECT
    a.variant,
    COUNT(*)                                                   AS users,
    ROUND(AVG(f.revenue_net_14d_usd), 2)                       AS revenue_per_user_usd,
    ROUND(100.0 * SUM(f.refund_14d)
          / NULLIF(SUM(f.reached_paid_conversion), 0), 2)      AS refund_rate_paid_pct,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP
          (ORDER BY f.time_to_activate_hours)::numeric, 1)     AS median_hours_to_activate,
    ROUND(AVG(f.time_to_activate_hours), 1)                    AS mean_hours_to_activate
FROM experiment_assignments a
JOIN funnel_user_level f ON f.user_id = a.user_id
GROUP BY a.variant
ORDER BY a.variant;
