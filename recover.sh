for i in $(seq 1 200); do
  test -s "vault/$wal" && break
  sleep .1
done
test -s "vault/$wal" || { tail live.log; exit 1; }
cat >>past/postgresql.conf <<CFG
port=5433
archive_mode=off
restore_command='cp /drill/vault/%f %p'
recovery_target_xid='$xid'
recovery_target_inclusive=off
recovery_target_action='pause'
CFG
touch past/recovery.signal
pg_ctl -D past -l /drill/past.log -w -t 25 start || { tail past.log; exit 1; }
for i in $(seq 1 100); do
  test "$(psql -h /drill -p 5433 -d postgres -Atc 'SELECT pg_get_wal_replay_pause_state()')" = paused && exit 0
  sleep .1
done
tail past.log
exit 1