CREATE TEMP VIEW differences AS
  (SELECT * FROM reference_notes
   EXCEPT ALL
   SELECT * FROM notes WHERE firm = 1)
UNION ALL
  (SELECT * FROM notes WHERE firm = 1
   EXCEPT ALL
   SELECT * FROM reference_notes);