SELECT coalesce(json_agg(row_to_json(f) ORDER BY f.id),'[]') FROM (
  SELECT f0.*, (SELECT json_agg(row_to_json(p) ORDER BY p.id) FROM (
    SELECT p0.*, (SELECT json_agg(row_to_json(t) ORDER BY t.id) FROM (
      SELECT t0.*,(SELECT coalesce(json_agg(n ORDER BY n.id),'[]') FROM notes n
       WHERE (n.firm,n.project,n.task)=(t0.firm,t0.project,t0.id)) AS notes
      FROM tasks t0 WHERE (t0.firm,t0.project)=(p0.firm,p0.id)
    ) t) AS tasks FROM projects p0 WHERE p0.firm=f0.id
  ) p) AS projects FROM firms f0
) f;