using namespace System.Management.Automation.Language

# Parse untrusted text only. Never invoke the script or evaluate its expressions.
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false, $true)

function Get-StaticCommandName([CommandAst]$Command) {
    return ([string]$Command.GetCommandName() -replace '^Microsoft\.PowerShell\.Utility\\', '')
}

function Get-DirectValue([Ast]$Node) {
    while ($null -ne $Node) {
        if ($Node -is [ParenExpressionAst]) { $Node = $Node.Pipeline }
        elseif ($Node -is [PipelineAst] -and $Node.PipelineElements.Count -eq 1) { $Node = $Node.PipelineElements[0] }
        elseif ($Node -is [CommandExpressionAst]) { $Node = $Node.Expression }
        elseif ($Node -is [SubExpressionAst] -and $Node.SubExpression.Statements.Count -eq 1) { $Node = $Node.SubExpression.Statements[0] }
        else { return $Node }
    }
}

function Get-ExpressionSource([CommandAst]$Command) {
    $elements = $Command.CommandElements
    $value = $null
    for ($i = 1; $i -lt $elements.Count; $i++) {
        $item = $elements[$i]
        if ($item -is [CommandParameterAst]) {
            if ($item.ParameterName -in 'Verbose', 'Debug') { continue }
            if ($item.ParameterName -ne 'Command') { return }
            $item = $item.Argument ?? $elements[$i + 1]
        }
        $value = $item
        break
    }
    if ($null -eq $value -and $Command.Parent -is [PipelineAst]) {
        $pipeline = $Command.Parent.PipelineElements
        $index = $pipeline.IndexOf($Command)
        if ($index -gt 0) { $value = $pipeline[$index - 1] }
    }
    $value = Get-DirectValue $value
    if ($value -is [MemberExpressionAst] -and $value -isnot [InvokeMemberExpressionAst] -and
        $value.Member -is [StringConstantExpressionAst] -and $value.Member.Value -eq 'Content') {
        $value = Get-DirectValue $value.Expression
    }
    if ($value -is [CommandAst] -and (Get-StaticCommandName $value) -in $webCommands) {
        $parameters = $value.CommandElements.ParameterName
        if ('OutFile' -in $parameters -and 'PassThru' -notin $parameters) { return }
        return $value
    }
}

function New-Finding($Rule, $Node, $Block, $Source = $null) {
    # Hash the relevant tokens, never file names, locations, or diagnostic messages.
    $parts = [Collections.Generic.List[string]]::new()
    $parts.Add($Rule)
    if ($Node -is [CommandAst]) {
        $start = [Math]::Min($Node.Extent.StartOffset, ($Source ?? $Node).Extent.StartOffset)
        # Index only files with findings. Avoid rereading every preceding token per hit.
        if ($null -eq $script:offsets) { $script:offsets = [int[]]$tokens.Extent.StartOffset }
        $index = [Array]::BinarySearch($script:offsets, $start)
        if ($index -lt 0) {
            # Commands inside interpolated strings have no top-level token.
            $parts.Add($Node.Extent.Text.ToLowerInvariant())
        } else {
            for (; $index -lt $tokens.Count -and $script:offsets[$index] -lt $Node.Extent.EndOffset; $index++) {
                $token = $tokens[$index]
                if ($token.Kind -notin 'Comment', 'NewLine', 'LineContinuation') { $parts.Add($token.Text.ToLowerInvariant()) }
            }
        }
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes(($parts -join [char]0))
    $key = [BitConverter]::ToString($digest.ComputeHash($bytes)).Replace('-', '').ToLowerInvariant()
    return @{ id = $id; rule = $Rule; line = [Math]::Max(1, [int]$Node.Extent.StartLineNumber); block = $Block; key = $key }
}

$webCommands = 'Invoke-WebRequest', 'Invoke-RestMethod', 'iwr', 'irm'
$digest = [Security.Cryptography.SHA256]::Create()
try {
    $batch = [System.Text.Json.JsonDocument]::Parse([Console]::In.ReadToEnd())
    $findings = @(foreach ($record in $batch.RootElement.EnumerateArray()) {
        $id = $record.GetProperty('id').GetInt32()
        $text = $record.GetProperty('text').GetString()
        $script:offsets = $tokens = $errors = $null
        try { $tree = [Parser]::ParseInput($text, [ref]$tokens, [ref]$errors) }
        catch {
            New-Finding 'ps-parse' $null $false
            continue
        }
        if ($errors.Count) { New-Finding 'ps-parse' $errors[0] $false }
        foreach ($command in $tree.FindAll({ param($node) $node -is [CommandAst] }, $true)) {
            $name = Get-StaticCommandName $command
            if ($name -in $webCommands) {
                foreach ($arg in $command.CommandElements) {
                    if ($arg -isnot [CommandParameterAst] -or $arg.ParameterName -ne 'SkipCertificateCheck') { continue }
                    $value = Get-DirectValue $arg.Argument
                    if ($value -is [VariableExpressionAst] -and $value.VariablePath.UserPath -in 'false', 'null') { continue }
                    $enabled = $null -eq $arg.Argument -or ($value -is [VariableExpressionAst] -and $value.VariablePath.UserPath -eq 'true')
                    if ($value -is [ConstantExpressionAst] -and $value.Value -is [int]) {
                        if ($value.Value -eq 0) { continue }
                        $enabled = $value.Value -eq 1
                    }
                    New-Finding 'ps-skip-certificate' $command $enabled
                }
            }
            elseif ($name -in 'Invoke-Expression', 'iex') {
                $source = Get-ExpressionSource $command
                if ($source) { New-Finding 'ps-download-exec' $command $true $source }
                else { New-Finding 'ps-invoke-expression' $command $false }
            }
        }
    })
    [Console]::WriteLine((ConvertTo-Json -InputObject $findings -Compress))
} catch {
    # Do not expose the JSON, script contents, paths, or parser diagnostics on failure.
    [Console]::WriteLine('[]')
    exit 2
} finally {
    $digest.Dispose()
}
