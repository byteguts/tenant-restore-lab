umask 077
mkdir vault
initdb -D live --encoding=UTF8 --locale=C --auth-local=trust --auth-host=reject >/dev/null
cat >>live/postgresql.conf <<'CFG'
listen_addresses = ''
unix_socket_directories = '/drill'
archive_mode = on
archive_command = 'test ! -f /drill/vault/%f && cp %p /drill/staging && mv /drill/staging /drill/vault/%f'
wal_level = replica
shared_buffers = '32MB'
CFG
pg_ctl -D live -l /drill/live.log -w start