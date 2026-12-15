# Único paso del usuario: funcionalidades adentro, URL afuera.
# No regenera la aplicación: las specs en specs/ ya son la fuente de verdad.
# No usa kind. No toca contenedores cuyo nombre contenga billetera.
# No borra la instancia, la clave ni el security group.
# No abre puertos. No cambia el tipo de instancia. No imprime secretos.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

if (-not $PSScriptRoot) {
    Write-Host "Ejecuta este archivo como script: .\entregar.ps1"
    exit 1
}

$ProjectRoot = $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot

$OrchestratorHealth = "http://127.0.0.1:8000/api/v1/health"
$InstanceId = "i-0b319d286d6b02dd9"
$Region = "sa-east-1"
$Profile = "default"

function Format-Native {
    param($Value)
    if ($null -eq $Value) {
        return ""
    }
    $lines = foreach ($item in @($Value)) {
        if ($item -is [System.Management.Automation.ErrorRecord]) {
            $message = $item.Exception.Message
            if ([string]::IsNullOrWhiteSpace($message) -and $null -ne $item.TargetObject) {
                $message = "$($item.TargetObject)"
            }
            if ([string]::IsNullOrWhiteSpace($message)) {
                continue
            }
            $message
        } else {
            $item.ToString()
        }
    }
    return (($lines | ForEach-Object { "$_" }) -join [Environment]::NewLine).Trim()
}

# Windows PowerShell 5.1 trata el stderr nativo redirigido con 2>&1 como error
# terminante si ErrorActionPreference es Stop, y aborta antes de $LASTEXITCODE.
function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Command
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $arguments = @()
        if ($Command.Length -gt 1) {
            $arguments = $Command[1..($Command.Length - 1)]
        }
        $output = & $Command[0] @arguments 2>&1
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    [pscustomobject]@{
        ExitCode = $code
        Text = (Format-Native $output)
        Raw = @($output)
    }
}

function Test-PublicIPv4 {
    param([string]$Value)
    $address = [System.Net.IPAddress]::None
    $parsed = [System.Net.IPAddress]::TryParse($Value, [ref]$address)
    if (-not $parsed) {
        return $false
    }
    return $address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork
}

function Test-Http200 {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [int]$TimeoutSec = 5
    )
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSec -Method Get
        return ($response.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Wait-Http200 {
    param(
        [Parameter(Mandatory = $true)][string[]]$Urls,
        [Parameter(Mandatory = $true)][TimeSpan]$Limit,
        [int]$SleepSeconds = 10,
        [int]$TimeoutSec = 10
    )
    $watch = [Diagnostics.Stopwatch]::StartNew()
    do {
        $allOk = $true
        foreach ($url in $Urls) {
            if (-not (Test-Http200 -Url $url -TimeoutSec $TimeoutSec)) {
                $allOk = $false
                break
            }
        }
        if ($allOk) {
            return $true
        }
        $remain = [int]($Limit - $watch.Elapsed).TotalSeconds
        if ($remain -le 0) {
            return $false
        }
        $pause = [int][Math]::Min($SleepSeconds, $remain)
        if ($pause -gt 0) {
            Start-Sleep -Seconds $pause
        }
    } while ($watch.Elapsed -lt $Limit)
    return $false
}

$featuresPath = Join-Path $ProjectRoot "funcionalidades.md"
if (-not (Test-Path -LiteralPath $featuresPath)) {
    Write-Host "funcionalidades.md no existe o está vacío."
    exit 1
}

$features = [System.IO.File]::ReadAllText($featuresPath).Trim().Trim([char]0xFEFF).Trim()
$featureLines = @($features -split '\r?\n' | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
if ($featureLines.Count -lt 1) {
    Write-Host "funcionalidades.md está vacío."
    exit 1
}

Write-Host "Las specs en specs/ son la fuente de verdad ya generada."

if (Test-Http200 -Url $OrchestratorHealth -TimeoutSec 5) {
    Write-Host "El orquestador local ya responde."
} else {
    Write-Host "El orquestador no responde. Se levanta el compose local."

    $context = Invoke-Native -Command @("docker", "context", "show")
    $contextCode = $context.ExitCode
    $contextText = $context.Text
    if ($contextCode -ne 0) {
        Write-Host "Docker no está disponible. No se llama a AWS."
        if ($contextText) {
            Write-Host $contextText
        }
        exit 1
    }
    if ($contextText -match "kind" -or $contextText -match "billetera") {
        Write-Host "El contexto de Docker es kind o billetera. No se usa y no se toca."
        exit 1
    }

    $serviceResult = Invoke-Native -Command @("docker", "compose", "-f", "docker-compose.yml", "config", "--services")
    $serviceCode = $serviceResult.ExitCode
    if ($serviceCode -ne 0) {
        Write-Host "No se pudo leer el compose local. No se llama a AWS."
        if ($serviceResult.Text) {
            Write-Host $serviceResult.Text
        }
        exit 1
    }
    foreach ($service in @($serviceResult.Raw)) {
        $serviceName = (Format-Native $service)
        if ([string]::IsNullOrWhiteSpace($serviceName)) {
            continue
        }
        if ($serviceName -match "billetera") {
            Write-Host "El compose tiene un servicio con billetera en el nombre. No se toca."
            exit 1
        }
    }

    # -d sigue con el arnés. --no-build no regenera las imágenes ya construidas.
    & docker compose -f docker-compose.yml up -d --no-build
    if ($LASTEXITCODE -ne 0) {
        Write-Host "No se pudo levantar el compose local. No se llama a AWS."
        exit 1
    }

    $psResult = Invoke-Native -Command @("docker", "compose", "-f", "docker-compose.yml", "ps", "-a")
    $psText = $psResult.Text
    if ($psText -match "billetera") {
        Write-Host "Apareció un contenedor con billetera. No se toca y no se llama a AWS."
        exit 1
    }

    Write-Host "Esperando al orquestador local."
    $localReady = Wait-Http200 -Urls @($OrchestratorHealth) -Limit ([TimeSpan]::FromMinutes(4)) -SleepSeconds 5 -TimeoutSec 5
    if (-not $localReady) {
        # Sin orquestador local el arnés no puede pasar: no se corre y no se llama a AWS.
        Write-Host "El orquestador local no respondió. No se llama a AWS."
        exit 1
    }
}

$env:ORCHESTRATOR_URL = "http://127.0.0.1:8000"
$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$harnessScript = Join-Path $ProjectRoot "harness\run_harness.py"
$harnessCode = 1
try {
    if (Test-Path -LiteralPath $venvPython) {
        & $venvPython $harnessScript
    } else {
        & python $harnessScript
    }
    $harnessCode = $LASTEXITCODE
} catch {
    Write-Host $_.Exception.Message
    $harnessCode = 1
}
if ($null -eq $harnessCode -or $harnessCode -ne 0) {
    Write-Host "Las pruebas fallaron. No se llama a AWS."
    if ($harnessCode -is [int] -and $harnessCode -gt 0) {
        exit $harnessCode
    }
    exit 1
}

$env:AWS_PAGER = ""
$env:AWS_CLI_AUTO_PROMPT = "off"

Write-Host "Pruebas pasadas. Encendiendo la instancia."

$start = Invoke-Native -Command @("aws", "ec2", "start-instances", "--instance-ids", "i-0b319d286d6b02dd9", "--region", "sa-east-1", "--profile", "default")
$startCode = $start.ExitCode
$startText = $start.Text
if ($startCode -ne 0) {
    Write-Host "Error de AWS al encender la instancia:"
    if ($startText) {
        Write-Host $startText
    }
    exit 1
}

$wait = Invoke-Native -Command @("aws", "ec2", "wait", "instance-running", "--instance-ids", $InstanceId, "--region", $Region, "--profile", $Profile)
$waitCode = $wait.ExitCode
$waitText = $wait.Text
if ($waitCode -ne 0) {
    Write-Host "Error de AWS al esperar el estado running:"
    if ($waitText) {
        Write-Host $waitText
    }
    exit 1
}

$ip = $null
$ipWatch = [Diagnostics.Stopwatch]::StartNew()
while ($ipWatch.Elapsed -lt [TimeSpan]::FromMinutes(2)) {
    $ipResult = Invoke-Native -Command @("aws", "ec2", "describe-instances", "--instance-ids", $InstanceId, "--region", $Region, "--profile", $Profile, "--query", "Reservations[0].Instances[0].PublicIpAddress", "--output", "text")
    $ipCode = $ipResult.ExitCode
    $ipText = $ipResult.Text
    if ($ipCode -ne 0) {
        Write-Host "Error de AWS al leer la IP pública:"
        if ($ipText) {
            Write-Host $ipText
        }
        exit 1
    }
    foreach ($line in ($ipText -split '\r?\n')) {
        $candidate = $line.Trim()
        if (Test-PublicIPv4 $candidate) {
            $ip = $candidate
            break
        }
    }
    if ($ip) {
        break
    }
    Start-Sleep -Seconds 5
}

if (-not $ip) {
    Write-Host "AWS no devolvió una IP pública. No se inventa una URL."
    exit 1
}

Write-Host "Esperando respuesta de la instancia."
$remoteReady = Wait-Http200 -Urls @("http://$ip/", "http://$ip/api/v1/health") -Limit ([TimeSpan]::FromMinutes(8)) -SleepSeconds 10 -TimeoutSec 10
if (-not $remoteReady) {
    Write-Host "La instancia quedó en running, pero no respondió 200 en 8 minutos. No se publica una URL."
    exit 1
}

Write-Host "URL: http://$ip/"
exit 0
