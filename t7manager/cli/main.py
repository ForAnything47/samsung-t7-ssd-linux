"""CLI argument parsing and dispatch to common operation implementations."""

from functools import partial
import json
from pathlib import Path
import sys

from t7manager import errors
from t7manager.storage import records
from t7manager.cli import commands, i18n, output, parser, selection
from t7manager.services import execution


ACTION_PLANS = {
    "unlock": "Discovery → 현재 암호 1회 → 익명 상태·인증·잠금 해제 → Relink → 상태 확인",
    "status": "Discovery로 잠금 상태 조회 (비밀번호 보안 여부 단독 확정 불가)",
    "probe": "INQUIRY·Discovery 조회 및 프로파일 비교 (unlock 호환성 검증 아님)",
    "probe-default-credential": "익명 AdminSP → 기본 credential 구조 조회 → 종료·상태 확인 (값 저장 없음)",
    "change-password": "보안 활성·잠금 해제 확인 → 현재 암호 1회·새 암호 2회 → 변경·커밋 → 새 암호 인증",
    "set-password": "비활성 보안 모드 확인 → 새 암호 2회 → 기본 credential 인증·설정·커밋 → 두 인증·모드·상태 확인",
    "remove-password": "보안 활성·잠금 해제 확인 → 현재 암호 1회 → 제거·커밋 → 두 기본 credential 인증·모드·상태 확인",
}


EXTRA_PLANS = {
    "smart": "SMART 상태와 사용량 조회 (마운트 가능)",
    "protection": "잠금 및 비밀번호 보호 상태 검증",
    "password": "보호 상태 확인 후 해당 작업을 대화형으로 선택",
}


def finish(report, args):
    failed = (report.get("error") or report.get("result_save_error") or
              (not report.get("dry_run") and not report["complete"]))
    if not args.quiet or failed:
        output.display_diagnostic(report, args.json, verbose=args.verbose or args.all)
    return int(bool(failed))


def list_cli(args):
    return host_cli("list", args)


def host_cli(action, args):
    report = {"action": action, "complete": False, "commands": [], "dry_run": False,
              "save_results": False, "result_path": None, "device_commands_sent": False}
    try:
        commands.inspect(action, args, report)
    except errors.Stop as exc:
        report.update(error=str(exc), error_stage="장치 선택")
    except KeyboardInterrupt:
        report.update(error="interrupted", error_stage="장치 선택")
    except Exception:
        report.update(error="local_error", error_stage="장치 선택")
    report["diagnostic"] = output.diagnostic_summary(report)
    return finish(i18n.localized_report(report), args)


def diagnostic_cli(action, argv, *, host_adapter=None):
    """Accept either validated CLI options or a legacy explicit action and argv."""
    if isinstance(argv, (list, tuple)):
        try:
            name = ["status", "--protection"] if action == "protection" else [action]
            parsed, args = parser.parse([*name, *argv])
            if parsed != action or args.help:
                raise errors.Stop("invalid_arguments")
        except errors.Stop as exc:
            return parse_error(exc, argv)
    else:
        args = argv
    request = execution.Request(
        serial=args.serial, execute=args.execute,
        allow_unverified_model=args.allow_unverified_model, save_results=args.save_results,
    )
    result = execution.execute(action, request, host_adapter=host_adapter,
                               pick=partial(selection.pick_device, args), prompts=commands)
    if "planned_queries" in result:
        result["plan"] = EXTRA_PLANS.get(action) or ACTION_PLANS[action]
    result = output.prepare_report(result)
    if result.get("result_path"):
        try:
            records.save(Path(result["result_path"]), result)
        except (Exception, KeyboardInterrupt):
            # Preserve an observed device outcome even if the final save failed.
            result["result_save_error"] = "result_save_failed"
            result["result_save_error_stage"] = "결과 파일 저장"
            result = output.prepare_report(result)
    return finish(result, args)


def parse_error(exc, argv):
    report = {"action": "cli", "complete": False, "commands": [],
              "dry_run": "--execute" not in argv, "result_path": None,
              "device_commands_sent": False, "changes_may_have_occurred": False,
              "error": str(exc), "error_stage": "옵션 해석"}
    if getattr(exc, "suggestion", None):
        report["suggestion"] = exc.suggestion
    report["diagnostic"] = output.diagnostic_summary(report)
    output.display_diagnostic(i18n.localized_report(report), "--json" in argv or "-j" in argv)
    return 1


def _main(argv):
    try:
        action, args = parser.parse(argv)
    except errors.Stop as exc:
        return parse_error(exc, argv)
    if action == "version":
        print(json.dumps({"version": parser.VERSION}) if args.json else "t7 " + parser.VERSION)
        return 0
    if args.help:
        parser.show_help(action if args.words else None)
        if args.words:
            raise SystemExit(0)
        return 0
    if action == "list":
        code = list_cli(args)
        if not argv and not code:
            parser.show_help()
        return code
    if action in parser.HOST:
        return host_cli(action, args)
    return diagnostic_cli(action, args)


def main(argv=None):
    """Select language before parsing/help/prompts, and restore library context."""
    # Language context lives in the i18n module.
    previous = i18n.LANGUAGE
    args = list(sys.argv[1:] if argv is None else argv)
    i18n.LANGUAGE = i18n.locale_language()
    # Inspect the language for localized parser errors, but keep the original
    # option boundaries so a missing selector value can never be filled in.
    language_only = True
    try:
        index = 0
        while index < len(args):
            token = args[index]
            if token == "--lang" or token.startswith("--lang="):
                if token == "--lang":
                    index += 1
                    value = args[index] if index < len(args) else None
                else:
                    value = token.split("=", 1)[1]
                if value not in ("en", "ko"):
                    return parse_error(errors.Stop("invalid_language"), args)
                i18n.LANGUAGE = value
            else:
                language_only = False
            index += 1
        return _main([] if language_only else args)
    finally:
        i18n.LANGUAGE = previous
