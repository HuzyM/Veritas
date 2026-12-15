# Run from the repository root in a fresh PowerShell 7 process.
param([switch]$TestSuite,[switch]$Workspace,[switch]$BrowserTest)
if (($TestSuite -and ($Workspace -or $BrowserTest)) -or ($Workspace -and $BrowserTest)) { throw 'Choose a single demo mode.' }
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$name = 'veritas-local-dynamic'
$image = 'postgres@sha256:cf78e76683b9ca8c5733cbbdce6c9262b45b6767934dd0a95e671f9a0fc20685'
if ((docker context show) -ne 'desktop-linux') { throw 'Use the local Docker Desktop Linux context.' }
if ($env:DOCKER_HOST) { throw 'Unexpected Docker endpoint override.' }
if ((docker context inspect desktop-linux --format '{{.Endpoints.docker.Host}}') -cne 'npipe:////./pipe/dockerDesktopLinuxEngine') { throw 'Expected Docker Desktop local pipe.' }
if ($name -notin @(docker ps -a --format '{{.Names}}')) {
    docker run --pull=never -d --name $name -p 127.0.0.1::5432 --memory 512m --cpus 2 -e POSTGRES_PASSWORD_FILE=/run/veritas-key --entrypoint sh $image -c 'umask 077; test -s /run/veritas-key || head -c 32 /dev/urandom | base64 > /run/veritas-key; exec docker-entrypoint.sh postgres' | Out-Null
}
if ((docker inspect --format '{{.Config.Image}}' $name) -ne $image) { throw 'Unexpected database image.' }
if ((docker inspect $name --format '{{json .HostConfig.PortBindings}}') -cne '{"5432/tcp":[{"HostIp":"127.0.0.1","HostPort":""}]}') { throw 'Unexpected port configuration.' }
if ((docker inspect --format '{{.State.Running}}' $name) -ne 'true') { docker start $name | Out-Null }
$bindings = @(docker port $name 5432/tcp)
if ($bindings.Count -ne 1 -or $bindings[0] -cnotmatch '\A127\.0\.0\.1:([1-9][0-9]{0,4})\z' -or [int]$Matches[1] -gt 65535) {
    throw 'Unexpected database port.'
}
docker exec $name sh -c 'for i in $(seq 1 30); do pg_isready -h 127.0.0.1 -U postgres -q && exit 0; sleep 1; done; exit 1'
$database = if ($TestSuite) { 'veritas_test' } else { 'veritas' }
if ((docker exec $name psql -U postgres -Atc "SELECT count(*) FROM pg_database WHERE datname='$database'") -eq '0') {
    docker exec $name createdb -U postgres $database
}
$master = docker exec $name cat /run/veritas-key
if (!$master) { throw 'Missing local database key.' }
$endpoint = "$($bindings[0])/$database"
try {
    $env:VERITAS_DATABASE_URL = "postgresql+psycopg://postgres:$([uri]::EscapeDataString($master))@$endpoint"
    .venv\Scripts\python -m alembic upgrade head
    if ($TestSuite) {
        $env:VERITAS_TEST_URL=$env:VERITAS_DATABASE_URL
        $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
        .venv\Scripts\python -m pytest -q tests
    } else {
        foreach ($role in 'veritas_api','veritas_worker') {
            $secret = [Convert]::ToHexString([Security.Cryptography.HMACSHA256]::HashData([Text.Encoding]::UTF8.GetBytes($master),[Text.Encoding]::UTF8.GetBytes($role)))
            if ((docker exec $name psql -U postgres -Atc "SELECT count(*) FROM pg_roles WHERE rolname='$role'") -eq '0') {
                "CREATE ROLE $role LOGIN PASSWORD '$secret';" | docker exec -i $name psql -U postgres -v ON_ERROR_STOP=1 2>$null | Out-Null
            }
            $allowed = "SELECT count(*) FROM pg_roles r WHERE rolname='$role' AND rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls) AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member=r.oid)"
            if ((docker exec $name psql -U postgres -Atc $allowed) -ne '1') { throw 'Unexpected service privileges.' }
            $url="postgresql+psycopg://${role}:${secret}@$endpoint"
            if ($role -eq 'veritas_api') { $env:VERITAS_API_URL=$url } else { $env:VERITAS_WORKER_URL=$url }
        }
        @"
GRANT SELECT, INSERT ON github_repository,github_receipt,github_delivery TO veritas_api;
GRANT UPDATE(active) ON github_repository TO veritas_api;
GRANT SELECT, INSERT ON review_decision TO veritas_api;
GRANT SELECT ON investigation,run_event TO veritas_api,veritas_worker;
GRANT INSERT ON run_event TO veritas_api,veritas_worker;
GRANT INSERT(workspace,id,request_key,policy,status), UPDATE(status,version,expires) ON investigation TO veritas_api;
GRANT UPDATE(status,version,expires,epoch,report,report_sha256) ON investigation TO veritas_worker;
"@ | docker exec -i $name psql -U postgres -d veritas -v ON_ERROR_STOP=1 | Out-Null
        $unsafeIntake = @"
SELECT EXISTS (
  SELECT FROM unnest(ARRAY['github_repository','github_receipt','github_delivery']) AS tables(t)
  WHERE has_any_column_privilege('veritas_worker', t, 'SELECT,INSERT,UPDATE')
    OR has_table_privilege('veritas_worker', t, 'DELETE,TRUNCATE')
    OR has_table_privilege('veritas_api', t, 'DELETE,TRUNCATE')
    OR (t <> 'github_repository' AND has_any_column_privilege('veritas_api', t, 'UPDATE'))
)
"@
        if ((docker exec $name psql -U postgres -d veritas -Atc $unsafeIntake) -ne 'f') { throw 'Unsafe intake grants.' }
        $unsafe = "SELECT has_any_column_privilege('veritas_api','review_decision','UPDATE') OR has_table_privilege('veritas_worker','review_decision','DELETE,TRUNCATE') OR has_table_privilege('veritas_api','review_decision','DELETE,UPDATE,TRUNCATE') OR has_any_column_privilege('veritas_worker','review_decision','INSERT,UPDATE,SELECT') OR has_column_privilege('veritas_api','investigation','report','UPDATE') OR has_column_privilege('veritas_api','investigation','report','INSERT') OR has_any_column_privilege('veritas_worker','investigation','INSERT') OR has_table_privilege('veritas_api','run_event','DELETE,UPDATE') OR has_table_privilege('veritas_worker','run_event','DELETE,UPDATE')"
        if ((docker exec $name psql -U postgres -d veritas -Atc $unsafe) -ne 'f') { throw 'Unsafe database grants.' }
        $env:VERITAS_DATABASE_URL=$null
        if ($BrowserTest) { .venv\Scripts\python -m backend.demo --browser-test }
        elseif ($Workspace) { .venv\Scripts\python -m backend.demo --workspace }
        else { .venv\Scripts\python -m backend.demo }
    }
} finally {
    $env:VERITAS_DATABASE_URL=$env:VERITAS_API_URL=$env:VERITAS_WORKER_URL=$env:VERITAS_TEST_URL=$null
}
