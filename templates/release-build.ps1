# Copy to the product as scripts/release-build.ps1; implement every TODO.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Version,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [Parameter(Mandatory)][string]$SourceSha,
    [Parameter(Mandatory)][string]$ToolchainReport
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
# Fail closed until the product implements all required gates:
# - install exact reviewed SDK/toolchain versions
# - restore locked dependencies; build and test the checked-out source
# - NT-01 through NT-06: non-interactive background build/tests, separate stdout/stderr logs,
#   mock UI/browser/external launch; preserve product warnings; approved real GUI acceptance separately
# - verify product entry points, contents, license notices and private data exclusion
# - emit only explicitly configured, stable asset basenames in OutputDirectory
# - emit actual reviewed toolchain IDs as a JSON string array at ToolchainReport
#   (e.g. @('dotnet:10.0.100','sdk:4.58.0') | ConvertTo-Json -AsArray)
# - any failure must terminate with nonzero exit status; do not swallow failures
throw 'Product release adapter not implemented.'
