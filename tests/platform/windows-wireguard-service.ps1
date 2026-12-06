$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$serviceName = 'WireGuardTunnel$nvpn0'
$tempRoot = Join-Path $env:TEMP ("nvpn-platform-test-" + [guid]::NewGuid().ToString("N"))
$msiPath = Join-Path $tempRoot "wireguard-amd64-1.1.1.msi"
$profilePath = Join-Path $tempRoot "nvpn0.conf"
$wireguardExe = Join-Path $env:ProgramFiles "WireGuard\wireguard.exe"
$wgExe = Join-Path $env:ProgramFiles "WireGuard\wg.exe"

function Assert-Admin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "The Windows platform test must run in an elevated administrator session."
    }
}

function Test-TcpReachability {
    param([string]$Address, [int]$Port = 443, [int]$TimeoutMs = 2200)
    $ip = [System.Net.IPAddress]::Parse($Address)
    $client = [System.Net.Sockets.TcpClient]::new($ip.AddressFamily)
    try {
        $task = $client.ConnectAsync($ip, $Port)
        if (-not $task.Wait($TimeoutMs)) { return $false }
        $task.GetAwaiter().GetResult()
        return $client.Connected
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

function Test-DnsUdpReachability {
    param([string]$Address, [int]$TimeoutMs = 2200)
    $ip = [System.Net.IPAddress]::Parse($Address)
    $client = [System.Net.Sockets.UdpClient]::new($ip.AddressFamily)
    try {
        $client.Client.ReceiveTimeout = $TimeoutMs
        $client.Connect($ip, 53)
        [byte[]]$query = @(
            0x4e,0x56,0x01,0x00,0x00,0x01,0,0,0,0,0,0,
            7,101,120,97,109,112,108,101,3,99,111,109,0,0,1,0,1
        )
        [void]$client.Send($query, $query.Length)
        if ($ip.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) {
            $remote = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::IPv6Any, 0)
        } else {
            $remote = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::Any, 0)
        }
        [byte[]]$reply = $client.Receive([ref]$remote)
        return $reply.Length -gt 12
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

function Wait-ServiceRunning {
    param([string]$Name, [int]$TimeoutSeconds = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $service = Get-Service -Name $Name -ErrorAction SilentlyContinue
        if ($service -and $service.Status -eq "Running") { return $service }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)
    throw "WireGuard tunnel service did not reach Running state: $Name"
}

function Set-ServiceStartMode {
    param([ValidateSet("auto", "demand")][string]$Mode)
    & sc.exe config $serviceName 'start=' $Mode | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "sc.exe could not set WireGuard tunnel service startup mode to $Mode."
    }
    $service = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
    $expected = if ($Mode -eq "auto") { "Auto" } else { "Manual" }
    if (-not $service -or $service.StartMode -ne $expected) {
        throw "Expected Windows Service Control Manager StartMode=$expected; received '$($service.StartMode)'."
    }
    Write-Host "PASS - Windows tunnel service startup mode is $expected"
}

$installedTunnel = $false
try {
    Assert-Admin
    New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null

    # Capture baseline reachability before a full-tunnel profile is installed.
    # If the hosted runner blocks a probe already, that probe is reported as
    # inconclusive rather than being misrepresented as a successful leak test.
    $physicalRoute4 = Get-NetRoute -AddressFamily IPv4 -DestinationPrefix "0.0.0.0/0" -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1
    $physicalRoute6 = Get-NetRoute -AddressFamily IPv6 -DestinationPrefix "::/0" -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1
    $baseline = @{
        IPv4Tcp = Test-TcpReachability -Address "1.1.1.1" -Port 443
        IPv4Dns = Test-DnsUdpReachability -Address "1.1.1.1"
        IPv6Tcp = Test-TcpReachability -Address "2606:4700:4700::1111" -Port 443
        IPv6Dns = Test-DnsUdpReachability -Address "2606:4700:4700::1111"
    }
    Write-Host ("Baseline probes: " + ($baseline | ConvertTo-Json -Compress))

    # Install only the official signed WireGuard runtime; use a disposable
    # tunnel profile with a documentation-only, intentionally unreachable peer.
    Invoke-WebRequest -Uri "https://download.wireguard.com/windows-client/wireguard-amd64-1.1.1.msi" -OutFile $msiPath
    $signature = Get-AuthenticodeSignature -FilePath $msiPath
    if ($signature.Status -ne "Valid") {
        throw "Official WireGuard MSI failed Authenticode verification: $($signature.Status)"
    }
    Write-Host "PASS - official WireGuard installer has a valid Authenticode signature"

    if (-not (Test-Path $msiPath)) { throw "Downloaded WireGuard MSI is missing: $msiPath" }
    $msiInfo = Get-Item -LiteralPath $msiPath
    if ($msiInfo.Length -lt 1000000) { throw "Downloaded WireGuard MSI is unexpectedly small ($($msiInfo.Length) bytes)." }
    $quotedMsiPath = '"' + $msiPath + '"'
    $msiArguments = "/i $quotedMsiPath /qn /norestart"
    $installProcess = Start-Process -FilePath "$env:SystemRoot\System32\msiexec.exe" -ArgumentList $msiArguments -Wait -PassThru
    $installExit = $installProcess.ExitCode
    Write-Host "WireGuard MSI size: $($msiInfo.Length) bytes; installer exit code: $installExit"
    if ($installExit -notin @(0, 3010)) {
        throw "WireGuard MSI installation failed with exit code $installExit."
    }
    if (-not (Test-Path $wireguardExe) -or -not (Test-Path $wgExe)) {
        throw "WireGuard command-line binaries were not installed in Program Files."
    }

    $clientPrivate = (& $wgExe genkey | Out-String).Trim()
    $peerPrivate = (& $wgExe genkey | Out-String).Trim()
    $peerPublic = ($peerPrivate | & $wgExe pubkey | Out-String).Trim()
    $presharedKey = (& $wgExe genpsk | Out-String).Trim()
    if (-not $clientPrivate -or -not $peerPublic -or -not $presharedKey) {
        throw "WireGuard could not generate the temporary test key material."
    }

    @"
[Interface]
PrivateKey = $clientPrivate
Address = 10.77.0.2/32
DNS = 10.77.0.1
MTU = 1380

[Peer]
PublicKey = $peerPublic
PresharedKey = $presharedKey
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = 192.0.2.1:51820
PersistentKeepalive = 25
"@ | Set-Content -Path $profilePath -Encoding ascii

    & $wireguardExe /installtunnelservice $profilePath
    $installTunnelExit = $LASTEXITCODE
    if ($installTunnelExit -ne 0) {
        throw "WireGuard tunnel service installation failed with exit code $installTunnelExit."
    }
    $installedTunnel = $true
    [void](Wait-ServiceRunning -Name $serviceName)
    Write-Host "PASS - WireGuard tunnel service starts with the peer deliberately offline"

    # Exercise the same Service Control Manager state the Tauri adapter reads
    # via sc.exe qc and changes via sc.exe config.
    Set-ServiceStartMode -Mode demand
    Set-ServiceStartMode -Mode auto
    [void](Wait-ServiceRunning -Name $serviceName)

    # Restart the tunnel service to model recovery after a service/network-stack
    # restart. The endpoint remains unreachable; the service must stay resident.
    Restart-Service -Name $serviceName -Force
    [void](Wait-ServiceRunning -Name $serviceName)
    Set-ServiceStartMode -Mode auto
    Write-Host "PASS - tunnel service remains resident and boot-start enabled after restart"

    # Install more-specific host routes through the original physical adapter.
    # This deliberately bypasses the WireGuard /1 split-default routes, so the
    # WFP kill-switch—not merely tunnel route selection—must block physical egress.
    $forcedIPv4 = $false
    $forcedIPv6 = $false
    if (($baseline.IPv4Tcp -or $baseline.IPv4Dns) -and $physicalRoute4 -and $physicalRoute4.NextHop -ne "0.0.0.0") {
        try {
            $null = New-NetRoute -DestinationPrefix "1.1.1.1/32" -InterfaceIndex $physicalRoute4.InterfaceIndex -NextHop $physicalRoute4.NextHop -RouteMetric 1 -PolicyStore ActiveStore -ErrorAction Stop
            $forcedIPv4 = $true
            Write-Host "PASS - added direct physical IPv4 host route to bypass the VPN split default"
        } catch {
            Write-Warning "INCONCLUSIVE - could not add the direct physical IPv4 host route: $_"
        }
    }
    if (($baseline.IPv6Tcp -or $baseline.IPv6Dns) -and $physicalRoute6 -and $physicalRoute6.NextHop -ne "::") {
        try {
            $null = New-NetRoute -DestinationPrefix "2606:4700:4700::1111/128" -InterfaceIndex $physicalRoute6.InterfaceIndex -NextHop $physicalRoute6.NextHop -RouteMetric 1 -PolicyStore ActiveStore -ErrorAction Stop
            $forcedIPv6 = $true
            Write-Host "PASS - added direct physical IPv6 host route to bypass the VPN split default"
        } catch {
            Write-Warning "INCONCLUSIVE - could not add the direct physical IPv6 host route: $_"
        }
    }

    # Probe direct physical egress by IP (not through the system DNS resolver).
    $checks = @(
        @{ Name = "IPv4 TCP"; Baseline = ($baseline.IPv4Tcp -and $forcedIPv4); Address = "1.1.1.1"; Kind = "tcp" },
        @{ Name = "IPv4 DNS/UDP"; Baseline = ($baseline.IPv4Dns -and $forcedIPv4); Address = "1.1.1.1"; Kind = "dns" },
        @{ Name = "IPv6 TCP"; Baseline = ($baseline.IPv6Tcp -and $forcedIPv6); Address = "2606:4700:4700::1111"; Kind = "tcp" },
        @{ Name = "IPv6 DNS/UDP"; Baseline = ($baseline.IPv6Dns -and $forcedIPv6); Address = "2606:4700:4700::1111"; Kind = "dns" }
    )
    foreach ($check in $checks) {
        if (-not $check.Baseline) {
            Write-Warning "INCONCLUSIVE - $($check.Name) could not reach its control endpoint before tunnel activation."
            continue
        }
        $after = if ($check.Kind -eq "tcp") {
            Test-TcpReachability -Address $check.Address
        } else {
            Test-DnsUdpReachability -Address $check.Address
        }
        if ($after) {
            throw "FAIL - $($check.Name) still reaches a public physical-network probe while the WireGuard peer is offline."
        }
        Write-Host "PASS - $($check.Name) public egress probe is blocked with the tunnel peer offline"
    }

    # Verify the WireGuard virtual adapter and its routed address. Route
    # prefix representation can differ by Windows build, so inspect routes
    # attached to this adapter rather than requiring exactly two split /1 rows.
    $wireguardAdapters = @(Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -eq "nvpn0" -or $_.InterfaceDescription -match "WireGuard" })
    if ($wireguardAdapters.Count -eq 0) {
        throw "The nvpn0 WireGuard virtual adapter was not created."
    }
    $wireguardIndexes = @($wireguardAdapters | ForEach-Object { $_.ifIndex })
    $addresses4 = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.InterfaceIndex -in $wireguardIndexes -and $_.IPAddress -eq "10.77.0.2" })
    if ($addresses4.Count -eq 0) {
        throw "The test IPv4 address was not assigned to the WireGuard adapter."
    }
    $routes4 = @(Get-NetRoute -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.InterfaceIndex -in $wireguardIndexes -and $_.DestinationPrefix -in @("0.0.0.0/0", "0.0.0.0/1", "128.0.0.0/1") })
    $routes6 = @(Get-NetRoute -AddressFamily IPv6 -ErrorAction SilentlyContinue |
        Where-Object { $_.InterfaceIndex -in $wireguardIndexes -and $_.DestinationPrefix -in @("::/0", "::/1", "8000::/1") })
    Write-Host "WireGuard adapter: $($wireguardAdapters.Name -join ', '); IPv4 full-tunnel routes: $($routes4.DestinationPrefix -join ', '); IPv6 full-tunnel routes: $($routes6.DestinationPrefix -join ', ')"
    if ($routes4.Count -eq 0) {
        throw "Windows full-tunnel IPv4 route was not installed on the WireGuard adapter."
    }
    if ($routes6.Count -eq 0) {
        throw "Windows full-tunnel IPv6 route was not installed on the WireGuard adapter."
    }
    Write-Host "PASS - Windows WireGuard adapter and IPv4/IPv6 full-tunnel routes are installed"
    Write-Host "PASS - Windows service and egress integration checks completed"
}
finally {
    Remove-NetRoute -DestinationPrefix "1.1.1.1/32" -Confirm:$false -ErrorAction SilentlyContinue
    Remove-NetRoute -DestinationPrefix "2606:4700:4700::1111/128" -Confirm:$false -ErrorAction SilentlyContinue
    if ($installedTunnel -and (Test-Path $wireguardExe)) {
        try {
            Stop-Service -Name $serviceName -Force -ErrorAction SilentlyContinue
            & $wireguardExe /uninstalltunnelservice nvpn0
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "Temporary WireGuard test tunnel cleanup returned exit code $LASTEXITCODE."
            }
        } catch {
            Write-Warning "Could not fully remove the temporary WireGuard test tunnel: $_"
        }
    }
    if (Test-Path $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
