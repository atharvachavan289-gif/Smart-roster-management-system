$ErrorActionPreference = 'Stop'
$baseUrl = 'http://127.0.0.1:8000'
$demoName = 'Change Handling Demo - 04 Jan 2027'

# Find the seeded primary employee for Sample D2C Brand 01.
$employees = Invoke-RestMethod -Method GET -Uri "$baseUrl/employees"
$employee = $employees | Where-Object { $_.employee_code -eq 'SMP001' } | Select-Object -First 1
if (-not $employee) {
    throw 'Could not find employee SMP001. Confirm the demo seed data is loaded.'
}

# Avoid accidentally generating the same demonstration roster twice.
$rosters = Invoke-RestMethod -Method GET -Uri "$baseUrl/rosters"
$existingDemo = $rosters | Where-Object { $_.name -eq $demoName -and $_.status -eq 'draft' } | Select-Object -First 1
if ($existingDemo) {
    throw "A draft '$demoName' already exists (ID $($existingDemo.id)). Delete that draft first or use a different demo name."
}

$generateBody = @{
    name = $demoName
    start_date = '2027-01-04'
    end_date = '2027-01-04'
    default_start_time = '09:00:00'
    default_end_time = '18:00:00'
} | ConvertTo-Json

$roster = Invoke-RestMethod -Method POST -Uri "$baseUrl/rosters/generate" -ContentType 'application/json' -Body $generateBody
$rosterId = [int]$roster.roster.id

$availabilityBody = @{
    employee_id = [int]$employee.id
    day_of_week = $null
    specific_date = '2027-01-04'
    start_time = $null
    end_time = $null
    is_available = $false
    reason = 'Employee reported unavailable after roster generation'
} | ConvertTo-Json

$availability = Invoke-RestMethod -Method POST -Uri "$baseUrl/availability" -ContentType 'application/json' -Body $availabilityBody
$validation = Invoke-RestMethod -Method POST -Uri "$baseUrl/rosters/$rosterId/validate"

Write-Host ''
Write-Host 'CHANGE-HANDLING DEMO RESULT' -ForegroundColor Cyan
Write-Host "Employee: $($employee.employee_code) - $($employee.full_name) (ID $($employee.id))"
Write-Host "Draft roster ID: $rosterId"
Write-Host "Availability change ID: $($availability.id)"
Write-Host "Assignments checked: $($validation.assignments_checked)"
Write-Host "Assignment issues: $($validation.assignment_issues)"
Write-Host "Coverage gaps: $($validation.coverage_gaps)"
Write-Host "Open conflicts: $($validation.open_conflicts)"
Write-Host "Publish ready: $($validation.publish_ready)"
Write-Host ''
$validation.conflicts | Select-Object type, severity, description | Format-Table -Wrap
Write-Host "Keep this roster as DRAFT for the demonstration. Do not publish it." -ForegroundColor Yellow
