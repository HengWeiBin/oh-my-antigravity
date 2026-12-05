<#
.SYNOPSIS
    oh-my-antigravity Installer (Windows PowerShell)
.DESCRIPTION
    Installs or updates oh-my-antigravity plugin for Google Antigravity 2.0 with
    Python 3.13+ runtime pre-flight checks and idempotent git logic.
.LINK
    https://github.com/HengWeiBin/oh-my-antigravity
#>

[CmdletBinding()]
param(
    [switch]$SetupHooks
)

$ErrorActionPreference = "Stop"

$RepoUrl = "https://github.com/HengWeiBin/oh-my-antigravity.git"

function Write-Info {
    param([string]$Message)
    Write-Host "-> $Message" -ForegroundColor Cyan
}

function Write-Success {
    param([string]$Message)
    Write-Host "[+] $Message" -ForegroundColor Green
}

function Write-WarningMsg {
    param([string]$Message)
    Write-Host "[!] $Message" -ForegroundColor Yellow
}

function Write-ErrorMsg {
    param([string]$Message)
    Write-Host "[x] $Message" -ForegroundColor Red
}

function Show-Banner {
    $bannerText = @'
   ___  __               __  __           ___         __  _                       __  __     
  / _ \/ /_  ____ __ _  / / / /_ _____   / _ | ___  / /_(_)__ ________ __  _____ / /_/ /_  __
 / // / _ \ /___// '  \/ /_/ / // /___/ / __ |/ _ \/ __/ / _ `/ __/ _ `/ |/ / // / __/ // / 
 \___/_//_/     /_/_/_/\____/\_, /     /_/ |_/_//_/\__/_/\_, /_/  \_,_/|___/\_, /\__/\_, /  
                            /___/                       /___/              /___/    /___/   
'@
    Write-Host $bannerText -ForegroundColor Cyan
    Write-Host "oh-my-antigravity - Release Readiness Installer" -ForegroundColor White
    Write-Host "Orchestration, Skills & Lifecycle Hooks for Google Antigravity 2.0" -ForegroundColor DarkGray
    Write-Host ""
}

function Resolve-TargetDir {
    if ($env:ANTIGRAVITY_PLUGINS_DIR) {
        if ($env:ANTIGRAVITY_PLUGINS_DIR.EndsWith("oh-my-antigravity", [System.StringComparison]::OrdinalIgnoreCase)) {
            return $env:ANTIGRAVITY_PLUGINS_DIR
        } else {
            return (Join-Path $env:ANTIGRAVITY_PLUGINS_DIR "oh-my-antigravity")
        }
    }

    $UserHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    return (Join-Path $UserHome ".gemini\config\plugins\oh-my-antigravity")
}

function Find-Command {
    param([string]$Name)
    try {
        return Get-Command $Name -ErrorAction SilentlyContinue
    } catch {
        return $null
    }
}

function Test-Prerequisites {
    Write-Info "Running pre-flight environment checks..."

    # Check Git
    $gitCmd = Find-Command "git"
    if (-not $gitCmd) {
        Write-ErrorMsg "git is required but was not found in PATH."
        Write-Host "  Please install Git for Windows before proceeding:" -ForegroundColor White
        Write-Host "    winget install Git.Git" -ForegroundColor Cyan
        Write-Host "    or download from https://git-scm.com/download/win" -ForegroundColor Cyan
        Write-Host ""
        exit 1
    }
    $gitVersion = (git --version 2>&1).Trim()
    Write-Success "Found git: $gitVersion"

    # Check Python >= 3.13 or uv
    $runtimeFound = $false
    $runtimeDesc = ""
    $script:DetectedPython = ""

    # Check uv
    $uvCmd = Find-Command "uv"
    if ($uvCmd) {
        try {
            $uvVersion = (& uv --version 2>&1 | Out-String).Trim()
            if ($LASTEXITCODE -eq 0 -and $uvVersion) {
                $runtimeFound = $true
                $runtimeDesc = $uvVersion
                $script:DetectedPython = "uv run python"
            }
        } catch {}
    }

    # Check py launcher (py -3.13)
    $pyCmd = Find-Command "py"
    if ($pyCmd) {
        try {
            $pyOutput = & py -3.13 -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')" 2>$null
            if ($LASTEXITCODE -eq 0 -and $pyOutput) {
                $runtimeFound = $true
                $desc = "py -3.13 (v$($pyOutput.Trim()))"
                $runtimeDesc = if ($runtimeDesc) { "$runtimeDesc + $desc" } else { $desc }
                $script:DetectedPython = "py -3.13"
            }
        } catch {}
    }

    # Check python in PATH
    $pythonCmd = Find-Command "python"
    if ($pythonCmd) {
        try {
            $isV313 = & python -c "import sys; sys.exit(0 if sys.version_info >= (3, 13) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $pyOutput = (& python -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')" 2>$null).Trim()
                $runtimeFound = $true
                $desc = "python (v$pyOutput)"
                $runtimeDesc = if ($runtimeDesc) { "$runtimeDesc + $desc" } else { $desc }
                $script:DetectedPython = "python"
            }
        } catch {}
    }

    # Check python3 in PATH
    $python3Cmd = Find-Command "python3"
    if ($python3Cmd -and -not $runtimeFound) {
        try {
            $isV313 = & python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 13) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $pyOutput = (& python3 -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')" 2>$null).Trim()
                $runtimeFound = $true
                $runtimeDesc = "python3 (v$pyOutput)"
                $script:DetectedPython = "python3"
            }
        } catch {}
    }

    if (-not $runtimeFound) {
        Write-ErrorMsg "Python >= 3.13 or uv is required to run oh-my-antigravity hooks."

        # Detect current version if present
        $currentPy = ""
        try {
            $currentPy = (python --version 2>&1).Trim()
        } catch {}

        if ($currentPy) {
            Write-Host "  Currently detected: $currentPy (requires >= 3.13)" -ForegroundColor DarkGray
            Write-Host ""
        } else {
            Write-Host "  No Python installation found in PATH." -ForegroundColor DarkGray
            Write-Host ""
        }

        Write-Host "  Recommended resolution:" -ForegroundColor White
        Write-Host "    1. Install uv (ultra-fast package & tool manager):" -ForegroundColor White
        Write-Host "       winget install astral-sh.uv" -ForegroundColor Cyan
        Write-Host '       or: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"' -ForegroundColor Cyan
        Write-Host "    2. Or install Python 3.13+ directly:" -ForegroundColor White
        Write-Host "       winget install Python.Python.3.13" -ForegroundColor Cyan
        Write-Host "       or download from https://www.python.org/downloads/" -ForegroundColor Cyan
        Write-Host ""
        exit 1
    }

    Write-Success "Found runtime prerequisite: $runtimeDesc"
}

function Install-OrUpdate {
    param([string]$TargetDir)

    if (Test-Path $TargetDir) {
        $gitDir = Join-Path $TargetDir ".git"
        if (Test-Path $gitDir) {
            Write-Info "Existing installation detected at: $TargetDir"
            $hasRemote = (git -C "$TargetDir" remote 2>$null)
            if ($hasRemote) {
                Write-Info "Updating repository via git pull --ff-only..."
                $prevEAP = $ErrorActionPreference
                $ErrorActionPreference = "SilentlyContinue"
                git -C "$TargetDir" pull --ff-only
                $pullExitCode = $LASTEXITCODE
                $ErrorActionPreference = $prevEAP

                if ($pullExitCode -eq 0) {
                    Write-Success "Repository updated successfully."
                } else {
                    Write-WarningMsg "git pull --ff-only returned exit code $pullExitCode. Local modifications or diverge may exist."
                }
            } else {
                Write-Info "Local repository detected. Skipping remote pull."
            }
        } else {
            Write-ErrorMsg "Target directory already exists but is not a Git repository:"
            Write-Host "  $TargetDir" -ForegroundColor White
            Write-Host "  Please remove or back up this directory, then run the installer again." -ForegroundColor Yellow
            Write-Host ""
            exit 1
        }
    } else {
        $parentDir = Split-Path $TargetDir -Parent
        if (-not (Test-Path $parentDir)) {
            Write-Info "Creating plugin directory tree: $parentDir"
            New-Item -ItemType Directory -Force -Path $parentDir | Out-Null
        }

        Write-Info "Cloning oh-my-antigravity repository into:"
        Write-Host "  $TargetDir" -ForegroundColor White
        git clone $RepoUrl "$TargetDir"
        if ($LASTEXITCODE -ne 0) {
            Write-ErrorMsg "git clone failed. Please check network connection and permissions."
            exit 1
        }
        Write-Success "Repository cloned successfully."
    }
}

function Update-CommandPlaceholders {
    param(
        $Node,
        [string]$PythonCmd,
        [string]$PluginDir
    )

    if ($null -eq $Node) {
        return
    }

    if ($Node -is [System.Collections.IEnumerable] -and -not ($Node -is [string]) -and -not ($Node -is [System.Management.Automation.PSCustomObject])) {
        foreach ($item in $Node) {
            Update-CommandPlaceholders -Node $item -PythonCmd $PythonCmd -PluginDir $PluginDir
        }
        return
    }

    if ($Node.PSObject -and $Node.PSObject.Properties) {
        foreach ($prop in $Node.PSObject.Properties) {
            if ($prop.Name -eq "command" -and ($prop.Value -is [string])) {
                $prop.Value = $prop.Value.Replace("{{PYTHON}}", $PythonCmd).Replace("{{PLUGIN_DIR}}", $PluginDir)
            } else {
                Update-CommandPlaceholders -Node $prop.Value -PythonCmd $PythonCmd -PluginDir $PluginDir
            }
        }
    }
}

function Configure-Hooks {
    param(
        [string]$TargetDir,
        [switch]$SetupHooks
    )

    $templatePath = Join-Path $TargetDir "hooks.template.json"
    $hooksPath = Join-Path $TargetDir "hooks.json"
    $setupScript = Join-Path $TargetDir "scripts\setup_hooks.py"

    if (-not $SetupHooks -and (Test-Path $hooksPath)) {
        Write-Info "Preserving existing portable hooks.json (pass -SetupHooks to regenerate for local Python)."
        return
    }

    Write-Info "Configuring hooks from template..."
    $normTargetDir = $TargetDir.Replace("\", "/")
    $pyCmd = if ($script:DetectedPython) { $script:DetectedPython } else { "python" }

    $configured = $false
    if (Test-Path $setupScript) {
        try {
            if ($pyCmd -eq "py -3.13") {
                & py -3.13 "$setupScript" --python "$pyCmd" --plugin-dir "$normTargetDir" | Out-Null
            } elseif ($pyCmd.StartsWith("uv run")) {
                & uv run python "$setupScript" --python "$pyCmd" --plugin-dir "$normTargetDir" | Out-Null
            } else {
                & $pyCmd "$setupScript" --python "$pyCmd" --plugin-dir "$normTargetDir" | Out-Null
            }
            if ($LASTEXITCODE -eq 0 -and (Test-Path $hooksPath)) {
                $configured = $true
                Write-Success "Hooks configured successfully via setup_hooks.py."
            }
        } catch {
            Write-WarningMsg "setup_hooks.py invocation failed; falling back to direct template replacement."
        }
    }

    if (-not $configured -and (Test-Path $templatePath)) {
        $fallbackPy = $pyCmd.Replace("\", "/")
        if ($fallbackPy -match '\s' -and -not ($fallbackPy.StartsWith('"') -and $fallbackPy.EndsWith('"')) -and $fallbackPy -match '/' -and -not ($fallbackPy -match '\s-')) {
            $fallbackPy = "`"$fallbackPy`""
        }
        $templateContent = [System.IO.File]::ReadAllText($templatePath, [System.Text.Encoding]::UTF8)
        $parsed = $templateContent | ConvertFrom-Json
        Update-CommandPlaceholders -Node $parsed -PythonCmd $fallbackPy -PluginDir $normTargetDir
        $rendered = ($parsed | ConvertTo-Json -Depth 10) + "`n"
        [System.IO.File]::WriteAllText($hooksPath, $rendered, [System.Text.UTF8Encoding]::new($false))
        Write-Success "Hooks configured via template fallback."
    }
}

function Verify-Installation {
    param([string]$TargetDir)

    Write-Info "Verifying plugin integrity..."

    $pluginJson = Join-Path $TargetDir "plugin.json"
    $hooksTemplateJson = Join-Path $TargetDir "hooks.template.json"
    $hooksJson = Join-Path $TargetDir "hooks.json"

    $missing = @()
    if (-not (Test-Path $pluginJson)) { $missing += "plugin.json" }
    if (-not (Test-Path $hooksTemplateJson)) { $missing += "hooks.template.json" }
    if (-not (Test-Path $hooksJson)) { $missing += "hooks.json" }

    if ($missing.Count -gt 0) {
        Write-ErrorMsg "Integrity check failed! Missing essential files: $($missing -join ', ')"
        exit 1
    }

    Write-Success "Integrity check passed (plugin.json, hooks.template.json, and hooks.json present)."
}

function Show-Success {
    param([string]$TargetDir)

    Write-Host ""
    Write-Host "========================================================================" -ForegroundColor Green
    Write-Host "  * oh-my-antigravity is successfully installed! *" -ForegroundColor Green
    Write-Host "========================================================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Install Location: $TargetDir" -ForegroundColor White
    Write-Host "  Version:          0.8.0" -ForegroundColor White
    Write-Host "  Status:           Ready for Google Antigravity 2.0" -ForegroundColor White
    Write-Host ""

    Write-Host "Next Steps:" -ForegroundColor White
    Write-Host "  1. Start or restart Google Antigravity to load the plugin." -ForegroundColor White
    Write-Host "  2. Verify installed plugins via Antigravity CLI:" -ForegroundColor White
    Write-Host "     agy plugin list" -ForegroundColor Cyan
    Write-Host "  3. Or inspect in GUI: Settings -> Customizations -> Plugins" -ForegroundColor White
    Write-Host '  4. Try invoking subagents (e.g. @Atlas, @Prometheus, @Hephaestus)' -ForegroundColor White
    Write-Host "     or explore bundled skills in skills/." -ForegroundColor White
    Write-Host ""

    Write-Host "Repository & Docs: https://github.com/HengWeiBin/oh-my-antigravity" -ForegroundColor DarkGray
    Write-Host ""
}

function Main {
    param([switch]$SetupHooks)

    Show-Banner
    $targetDir = Resolve-TargetDir
    Test-Prerequisites
    Install-OrUpdate -TargetDir $targetDir
    Configure-Hooks -TargetDir $targetDir -SetupHooks:$SetupHooks
    Verify-Installation -TargetDir $targetDir
    Show-Success -TargetDir $targetDir
}

Main -SetupHooks:$SetupHooks
