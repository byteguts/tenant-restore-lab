SELECT EXISTS(SELECT 1 FROM differences) AS has_diff \gset
\if :has_diff
  ROLLBACK;
  \echo ROLLBACK
\else
  COMMIT;
  \echo COMMIT
\endif