-- 01_funnel_conversion.sql  (PostgreSQL)
-- Funnel conversion from the events table: users per step,
-- % of signups, and step-to-step conversion.
-- Tables: events(user_id, event_name, event_timestamp, variant, channel, device)

WITH step_order AS (
    SELECT * FROM (VALUES
        (1, 'signup'), (2, 'email_verified'), (3, 'onboarding_completed'),
        (4, 'activated'), (5, 'trial_started'), (6, 'paid_conversion')
    ) AS t(step_no, event_name)
),
step_users AS (
    SELECT s.step_no, s.event_name,
           COUNT(DISTINCT e.user_id) AS users
    FROM step_order s
    LEFT JOIN events e ON e.event_name = s.event_name
    GROUP BY s.step_no, s.event_name
)
SELECT
    step_no,
    event_name,
    users,
    ROUND(100.0 * users / FIRST_VALUE(users) OVER (ORDER BY step_no), 1) AS pct_of_signups,
    ROUND(100.0 * users / LAG(users) OVER (ORDER BY step_no), 1)          AS step_conversion_pct,
    LAG(users) OVER (ORDER BY step_no) - users                            AS drop_off_users
FROM step_users
ORDER BY step_no;
