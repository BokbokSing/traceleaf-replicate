WITH thresholds AS (
  SELECT
    quantile_cont(disruption, 0.95) AS q95_d,
    quantile_cont(citations, 0.95) AS q95_c
  FROM papers
)
SELECT
  p.team_size,
  COUNT(*) AS n,
  AVG(p.disruption) AS mean_d,
  AVG(p.citations) AS mean_c,
  AVG(p.age) AS age_mean,
  MEDIAN(p.popularity) AS pop_median,
  AVG(CASE WHEN p.disruption >= t.q95_d THEN 1.0 ELSE 0.0 END) AS high_d,
  AVG(CASE WHEN p.citations >= t.q95_c THEN 1.0 ELSE 0.0 END) AS high_c
FROM papers p
CROSS JOIN thresholds t
WHERE p.team_size BETWEEN 1 AND 10
GROUP BY p.team_size
ORDER BY p.team_size;
