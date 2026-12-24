SELECT
  team_size,
  CASE
    WHEN citations = 1 THEN 1
    WHEN citations BETWEEN 2 AND 9 THEN 2
    WHEN citations BETWEEN 10 AND 23 THEN 3
    WHEN citations BETWEEN 24 AND 52 THEN 4
    WHEN citations BETWEEN 53 AND 83 THEN 5
    WHEN citations >= 84 THEN 6
  END AS band,
  COUNT(*) AS n,
  AVG(disruption) AS mean_d
FROM papers
WHERE team_size BETWEEN 1 AND 10
  AND citations > 0
GROUP BY team_size, band
ORDER BY team_size, band;
