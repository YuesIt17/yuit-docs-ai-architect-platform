# Phase 6 infrastructure smoke. Does not start Ollama, vLLM, or download model weights.
# From app/infra:
#   powershell -File scripts/phase6-docker-smoke.ps1
# Stop without deleting data:
#   docker compose -f docker-compose.phase6.yml stop
#   docker compose -f docker-compose.yml -f docker-compose.phase6-mock.yml --profile gateway --profile flags stop
# The volume coraium_phase6_pg belongs to this project only. Removing it is optional and destructive
# for this test database:
#   docker compose -f docker-compose.phase6.yml down
# Do not run `docker compose down -v` against the main project.

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

function Assert-NoModelServices([string[]]$Services, [string]$Label) {
    foreach ($name in @("ollama", "vllm")) {
        if ($Services -contains $name) {
            throw "$Label selected $name. Refusing to start a local model."
        }
    }
}

Write-Output "=== docker version ==="
docker version
Write-Output "=== compose version ==="
docker compose version

$overlay = docker compose -f docker-compose.yml -f docker-compose.phase6-mock.yml --profile gateway --profile flags config --services
Write-Output "=== overlay services ==="
$overlay
Assert-NoModelServices $overlay "gateway mock overlay"

$phase6 = docker compose -f docker-compose.phase6.yml config --services
Write-Output "=== phase6 services ==="
$phase6
Assert-NoModelServices $phase6 "phase6 stack"

Write-Output "=== start phase6 stack ==="
docker image inspect coraium-phase6-api:local *> $null
if ($LASTEXITCODE -ne 0) {
    docker compose -f docker-compose.phase6.yml build api
    if ($LASTEXITCODE -ne 0) { throw "phase6 image build failed: $LASTEXITCODE" }
}
docker compose -f docker-compose.phase6.yml up -d --no-build
if ($LASTEXITCODE -ne 0) { throw "phase6 compose up failed: $LASTEXITCODE" }

function Wait-Http([string]$Url, [int]$Attempts = 30) {
    for ($i = 0; $i -lt $Attempts; $i++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -lt 500) { return $response }
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    throw "timed out waiting for $Url"
}

Write-Output "=== phase6 postgres / redis / api ==="
docker compose -f docker-compose.phase6.yml ps
Wait-Http "http://127.0.0.1:18088/health" | Out-Null
Write-Output "api health ok"

Write-Output "=== flagd OFREP ==="
$flagBody = '{"context":{"targetingKey":"phase6","agent_id":"engineering-policy-reviewer","role":"category_manager","user_id":"u-mgr"}}'
$flags = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:18016/ofrep/v1/evaluate/flags" -ContentType "application/json" -Body $flagBody
$kill = @($flags.flags | Where-Object { $_.key -eq "kill_switch_agents" } | Select-Object -First 1)
if ($null -eq $kill.key) { throw "flagd bulk evaluation did not return kill_switch_agents" }
Write-Output ("kill_switch_agents=" + $kill.value)

Write-Output "=== litellm mock route ==="
$mockBody = '{"model":"chat-mock","messages":[{"role":"user","content":"phase6-probe"}]}'
try {
    $mock = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:14000/v1/chat/completions" -ContentType "application/json" -Headers @{ Authorization = "Bearer sk-kp-local-gateway" } -Body $mockBody -TimeoutSec 20
    Write-Output $mock.choices[0].message.content
    Write-Output "LITELLM_MOCK_OK"
} catch {
    Write-Output ("LITELLM_MOCK_FAIL " + $_.Exception.Message)
}

$key = "smoke-" + [guid]::NewGuid().ToString("N")
$create = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:18088/v1/agent-runs" -ContentType "application/json" -Headers @{ Authorization = "Bearer manager"; "Idempotency-Key" = $key } -Body '{"agent_id":"engineering-policy-reviewer","action_kind":"record_demo_policy_acknowledgement","policy_query":"Does this specification comply if it adds a direct Gemini client?"}'
Write-Output ("created " + $create.run_id + " " + $create.status)

$run = $null
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    $run = Invoke-RestMethod -Uri ("http://127.0.0.1:18088/v1/agent-runs/" + $create.run_id) -Headers @{ Authorization = "Bearer manager" }
    if ($run.status -eq "waiting_approval") { break }
}
if ($run.status -ne "waiting_approval") { throw "run did not reach waiting_approval: $($run.status)" }
Write-Output "waiting_approval"

Write-Output "=== stop worker, approve, start worker ==="
docker compose -f docker-compose.phase6.yml stop worker
$approveBody = @{ expected_version = $run.state_version; action_digest = $run.action_digest } | ConvertTo-Json
$approved = Invoke-RestMethod -Method Post -Uri ("http://127.0.0.1:18088/v1/agent-runs/" + $create.run_id + "/approve") -ContentType "application/json" -Headers @{ Authorization = "Bearer compliance" } -Body $approveBody
Write-Output ("approved " + $approved.status)
docker compose -f docker-compose.phase6.yml start worker
$done = $null
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    $done = Invoke-RestMethod -Uri ("http://127.0.0.1:18088/v1/agent-runs/" + $create.run_id) -Headers @{ Authorization = "Bearer compliance" }
    if ($done.status -eq "succeeded" -or $done.status -eq "failed" -or $done.status -eq "cancelled") { break }
}
Write-Output ("terminal " + $done.status)
if ($done.status -ne "succeeded") { throw "worker did not finish the run" }

Write-Output "=== restart api and read the same run ==="
docker compose -f docker-compose.phase6.yml restart api
Wait-Http "http://127.0.0.1:18088/health" | Out-Null
$after = Invoke-RestMethod -Uri ("http://127.0.0.1:18088/v1/agent-runs/" + $create.run_id) -Headers @{ Authorization = "Bearer manager" }
Write-Output ("after api restart " + $after.status)
if ($after.run_id -ne $create.run_id -or $after.status -ne "succeeded") { throw "run was not durable across api restart" }

Write-Output "=== redis stop does not block a read ==="
docker compose -f docker-compose.phase6.yml stop redis
$during = Invoke-RestMethod -Uri ("http://127.0.0.1:18088/v1/agent-runs/" + $create.run_id) -Headers @{ Authorization = "Bearer manager" }
Write-Output ("read during redis stop " + $during.status)
docker compose -f docker-compose.phase6.yml start redis

Write-Output "=== timed GETs (measured, not a capacity claim) ==="
$samples = @()
1..20 | ForEach-Object {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    Invoke-RestMethod -Uri ("http://127.0.0.1:18088/v1/agent-runs/" + $create.run_id) -Headers @{ Authorization = "Bearer manager" } | Out-Null
    $sw.Stop()
    $samples += $sw.Elapsed.TotalMilliseconds
}
$sorted = $samples | Sort-Object
$p50 = $sorted[[int][Math]::Floor(($sorted.Count - 1) * 0.50)]
$p95 = $sorted[[int][Math]::Floor(($sorted.Count - 1) * 0.95)]
Write-Output ("GET n=20 p50_ms={0:N1} p95_ms={1:N1}" -f $p50, $p95)
Write-Output "DRILL_OK"

Write-Output "=== start mock gateway and flagd (no llm profile) ==="
docker compose -f docker-compose.yml -f docker-compose.phase6-mock.yml --profile gateway --profile flags up -d --wait --wait-timeout 45 litellm-db litellm flagd
if ($LASTEXITCODE -ne 0) {
    Write-Output "OVERLAY_FAIL exit=$LASTEXITCODE"
} else {
    Write-Output "OVERLAY_OK"
}

Write-Output "SMOKE_OK"
Write-Output "Stop without deleting the test volume: docker compose -f docker-compose.phase6.yml stop"
