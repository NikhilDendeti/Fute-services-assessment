"""
Score the AI comparison against the golden dataset (backend/evals/cases) and gate on backend/evals/thresholds.json.

  python manage.py run_evals --provider fake                       # offline, deterministic, no key needed
  python manage.py run_evals --provider openai --runs 3 --rules    # live model, uses OPENAI_API_KEY from the environment

Exit code 1 when a gate fails, so it can run in CI. Live runs cost a few cents.
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.changes.ai.client import FakeAIClient, OpenAIClient
from apps.changes.evals import runner
from apps.changes.evals.cases import EVALS_DIR, load_cases, load_thresholds


class Command(BaseCommand):
    help = "Run the AI evaluation suite and write JSON + Markdown reports."

    def add_arguments(self, parser):
        parser.add_argument("--provider", choices=["fake", "openai"], default="fake")
        parser.add_argument("--runs", type=int, default=1)
        parser.add_argument("--rules", action="store_true", help="Apply the default department routing rules.")
        parser.add_argument("--no-guardrails", action="store_true", help="Measure the raw pipeline without guardrails.")
        parser.add_argument("--name", default="")
        parser.add_argument("--report-dir", default=str(EVALS_DIR / "reports"))
        parser.add_argument("--no-write", action="store_true")
        parser.add_argument("--case", action="append", help="Only run these case ids.")

    def handle(self, *args, provider, runs, rules, no_guardrails, name, report_dir, no_write, case, **options):
        cases = load_cases()
        if case:
            cases = [c for c in cases if c["id"] in case]
            if not cases:
                raise CommandError("No matching case ids.")
        if provider == "openai" and not settings.OPENAI_API_KEY:
            raise CommandError("OPENAI_API_KEY is not set.")
        client = OpenAIClient() if provider == "openai" else FakeAIClient()
        model = settings.OPENAI_MODEL if provider == "openai" else "fake"
        result = runner.run_all(cases, client, model=model, runs=max(1, runs), use_rules=rules,
                                 guardrails_on=not no_guardrails)
        report = runner.build_report(result, provider=provider, model=model, runs=max(1, runs), use_rules=rules,
                                     thresholds=load_thresholds(), guardrails_on=not no_guardrails)
        label = name or f"{provider}_{report['prompt_version']}{'_rules' if rules else ''}{'_noguard' if no_guardrails else ''}"
        if not no_write:
            runner.write_reports(report, report_dir, label)
        self.stdout.write(runner.to_markdown(report, label))
        if report["failures"]:
            self.stderr.write(self.style.ERROR(f"{len(report['failures'])} gate(s) failed."))
            raise SystemExit(1)
        self.stdout.write(self.style.SUCCESS("All gates passed."))
