"""Synthetic source strings only. PowerShell runs the parser, never these fixtures."""

import json
from pathlib import Path
import subprocess
import unittest


CHECKER = Path(__file__).resolve().with_name("check_powershell.ps1")


def invoke(payload):
    return subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-File", str(CHECKER)],
        input=payload, capture_output=True, encoding="utf-8", timeout=30,
    )


class PowerShellChecks(unittest.TestCase):
    def scan(self, *scripts):
        batch = [{"id": i, "text": text} for i, text in enumerate(scripts)]
        result = invoke(json.dumps(batch, ensure_ascii=False))
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertNotIn("비공개예시", result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        findings = json.loads(result.stdout)
        self.assertIsInstance(findings, list)
        for item in findings:
            self.assertEqual(set(item), {"id", "line", "rule", "block", "key"})
            self.assertIs(type(item["block"]), bool)
            self.assertRegex(item["key"], r"^[a-f0-9]{64}$")
        return findings

    def test_inert_text_and_safe_values(self):
        self.assertEqual(self.scan(
            "# iwr $url -SkipCertificateCheck | iex\n<# iex $x #>",
            "Write-Output 'Invoke-Expression (irm $url)'",
            "@'\niwr $url -SkipCertificateCheck | iex\n'@",
            "Invoke-WebRequest $url -SkipCertificateCheck:$false",
            "irm $url -SkipCertificateCheck:($false)",
            "irm $url -SkipCertificateCheck:0",
            "irm $url -SkipCertificateCheck:$null",
            "Write-Output -SkipCertificateCheck",
            "Invoke-WebRequest $url -OutFile $path",
            "& $engine --headless --version",
            "throw '비공개예시'",
        ), [])

    def test_certificate_switches_and_stable_keys(self):
        items = self.scan(
            "Invoke-WebRequest $url -SkipCertificateCheck",
            "# 비공개예시\n  INVOKE-WebRequest  $url `\n -skipcertificatecheck",
            r"Microsoft.PowerShell.Utility\Invoke-RestMethod $url -SkipCertificateCheck:$true",
            "if ($ok) { & 'iwr' $url -SKIPCERTIFICATECHECK:$flag }",
            "irm $url -SkipCertificateCheck:($config.enabled)",
            "irm $url -SkipCertificateCheck:1",
        )
        self.assertEqual([(r["id"], r["line"], r["block"]) for r in items], [
            (0, 1, True), (1, 2, True), (2, 1, True), (3, 1, False), (4, 1, False),
            (5, 1, True),
        ])
        self.assertEqual({r["rule"] for r in items}, {"ps-skip-certificate"})
        self.assertEqual(items[0]["key"], items[1]["key"])
        self.assertNotEqual(items[0]["key"], items[2]["key"])

    def test_direct_downloads_and_uncertain_sources(self):
        items = self.scan(
            "Invoke-RestMethod $url |\n Invoke-Expression",
            "iex ((iwr $url).Content)",
            "(Invoke-WebRequest $url).Content | IEX",
            "Invoke-Expression -Command (irm $url)",
            "Invoke-Expression -Command:$(irm $url)",
            "iwr $url -OutFile $path -PassThru | iex -Verbose",
            "$value = irm $url\niex $value",
            "iex (Write-Output (irm $url))",
            "iwr $url | Select-Object Name | iex",
            "iex (iwr $url).Headers",
            "iwr $url -OutFile $path | iex",
            "iex (iwr $url).Content()",
        )
        self.assertEqual([(r["id"], r["rule"], r["block"]) for r in items],
                         [(i, "ps-download-exec", True) for i in range(6)] +
                         [(i, "ps-invoke-expression", False) for i in range(6, 12)])
        self.assertEqual(items[0]["line"], 2)

    def test_repeated_calls_remain_distinct_and_singletons_are_arrays(self):
        call = "irm '비공개예시' -SkipCertificateCheck | iex\n"
        first, second, third, fourth = self.scan(call * 2)
        self.assertEqual([first["rule"], second["rule"]], ["ps-skip-certificate", "ps-download-exec"])
        self.assertEqual((first["key"], second["key"]), (third["key"], fourth["key"]))
        self.assertEqual((third["line"], fourth["line"]), (2, 2))
        self.assertEqual(len(self.scan("iex $value")), 1)

    def test_parse_errors_do_not_hide_other_commands(self):
        items = self.scan("$x = ) # 비공개예시\nirm $uri -SkipCertificateCheck", "iex $cmd")
        self.assertEqual([(r["id"], r["rule"], r["block"]) for r in items], [
            (0, "ps-parse", False), (0, "ps-skip-certificate", True),
            (1, "ps-invoke-expression", False),
        ])

    def test_empty_batch_and_invalid_transport(self):
        self.assertEqual(self.scan(), [])
        result = invoke('{"비공개예시":')
        self.assertEqual((result.returncode, result.stdout.strip(), result.stderr), (2, "[]", ""))


if __name__ == "__main__":
    unittest.main()
