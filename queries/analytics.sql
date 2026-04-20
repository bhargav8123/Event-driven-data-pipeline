-- Sample BigQuery Queries for User Activity Analytics
-- Dataset: user_activity.events

-- 1. Daily active users
SELECT event_date, COUNT(DISTINCT user_id) AS dau
FROM `project_id.user_activity.events`
WHERE event_date BETWEEN '2026-04-01' AND '2026-04-30'
GROUP BY event_date ORDER BY event_date;

-- 2. Event distribution by type (last 7 days)
SELECT event_type, event_category, COUNT(*) AS total,
  COUNT(DISTINCT user_id) AS users
FROM `project_id.user_activity.events`
WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
GROUP BY event_type, event_category ORDER BY total DESC;

-- 3. Hourly traffic heatmap
SELECT day_of_week, hour_of_day, COUNT(*) AS events
FROM `project_id.user_activity.events`
WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY day_of_week, hour_of_day ORDER BY hour_of_day;

-- 4. Conversion funnel
WITH ue AS (
  SELECT user_id, ARRAY_AGG(DISTINCT event_type) AS types
  FROM `project_id.user_activity.events`
  WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
  GROUP BY user_id
)
SELECT COUNT(*) AS users,
  COUNTIF('page_view' IN UNNEST(types)) AS viewed,
  COUNTIF('add_to_cart' IN UNNEST(types)) AS carted,
  COUNTIF('purchase' IN UNNEST(types)) AS purchased
FROM ue;

-- 5. Top users by activity
SELECT user_id, COUNT(*) AS events, COUNT(DISTINCT event_type) AS types
FROM `project_id.user_activity.events`
WHERE event_date = CURRENT_DATE()
GROUP BY user_id ORDER BY events DESC LIMIT 20;

-- 6. Device breakdown
SELECT device, COUNT(*) AS events, COUNT(DISTINCT user_id) AS users
FROM `project_id.user_activity.events`
WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY device ORDER BY events DESC;

-- 7. Ingestion lag monitoring
SELECT event_date,
  ROUND(AVG(TIMESTAMP_DIFF(ingested_at, event_timestamp, SECOND)), 2) AS avg_lag_s
FROM `project_id.user_activity.events`
WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
GROUP BY event_date ORDER BY event_date;

-- 8. Duplicate detection audit
SELECT dedup_id, COUNT(*) AS n
FROM `project_id.user_activity.events`
WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY)
GROUP BY dedup_id HAVING COUNT(*) > 1;
