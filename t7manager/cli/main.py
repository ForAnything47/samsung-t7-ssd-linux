"""CLI argument parsing and dispatch to common operation implementations."""

from datetime import datetime, timezone
import os
import resource
import shutil
import sys
import json
import uuid

from t7manager import device as device_api, errors, paths, records, safety, transport
from t7manager.cli import commands, i18n, output, parser, selection
from t7manager.operations import password as password_ops, probe as probe_ops, security as security_ops, unlock as unlock_ops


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
    """Keep the GUI worker's action + argv interface separate from CLI menus."""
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
    result = {"action": action, "complete": False, "commands": [], "dry_run": not args.execute,
              "save_results": args.save_results, "result_path": None}
    stage = "장치 선택"
    out = None
    try:
        info, stamp = selection.select(args, result)
        result["identity"] = info
        if not (device_api.is_supported_model(info["model"]) or
                ((action == "probe" or args.allow_unverified_model) and device_api.is_t7_family(info["model"]))):
            raise errors.Stop("unsupported_security_profile")
        result["allow_unverified_model"] = args.allow_unverified_model
        result["unverified_model"] = not device_api.is_supported_model(info["model"])
        if result["unverified_model"]:
            result["model_warning"] = i18n.tr("미검증 모델: 호환성과 데이터 안전성은 확인되지 않았습니다.")
        host = transport.UnverifiedModelHost() if args.allow_unverified_model else transport.Host()
        if host_adapter is not None:
            host = host_adapter(host)
        host_options = {"host": host} if args.allow_unverified_model or host_adapter is not None else {}
        if action == "smart":
            if args.execute:
                stage = "실행 환경 검사"
                if os.geteuid() != 0:
                    raise errors.Stop("execute_requires_sudo")
                stage = "장치 조회"
                result.update(commands.smart(info, args, stamp))
                if result.get("error"):
                    result["error_stage"] = stage
            else:
                result.update(planned_queries=["SMART"], plan=EXTRA_PLANS[action], device_commands_sent=False)
            result["diagnostic"] = output.diagnostic_summary(result)
            return finish(i18n.localized_report(result), args)
        state = records.state_for_identity(info)
        runroot = paths.data_root() / ("compatibility-runs" if action == "probe" else "runs")
        stage = "로그 저장 위치 검사"
        for path in ((paths.BASE, state, runroot) if args.save_results else (paths.BASE, state)):
            safety.local_output(path, info)
        stage = "장치 사용 여부 검사"
        result["usage"] = safety.usage_snapshot(info["device"])
        candidate = (
            safety.auto_unmount_candidate(result["usage"]) if action == "unlock" else None
        )
        result["host_checks_passed"] = result["usage"]["idle"] or candidate is not None
        if action == "unlock":
            result["planned_unmount"] = candidate
            result["automatic_unmount"] = True
        if not result["host_checks_passed"]:
            raise errors.Stop("device_in_use_unmount_or_stop_disk_work_first")
        if args.execute:
            stage = "실행 환경 검사"
            if os.geteuid() != 0:
                raise errors.Stop("execute_requires_sudo")
            if not shutil.which("sg_raw"):
                raise errors.Stop("sg_raw_required")
            if action == "password":
                commands.require_terminal()
            os.umask(0o077)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            stage = "동시 실행 검사"
            with records.run_lock(state):
                selection.recheck(stamp)
                if args.save_results:
                    records.ensure_result_root(runroot)
                out = (
                    runroot
                    / (
                        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                        + "-"
                        + uuid.uuid4().hex[:8]
                    )
                    if args.save_results
                    else None
                )
                stage = "장치 조회"
                if host_adapter is None and action in ("password", "remove-password"):
                    # Until dispatch, cancellation cannot have changed protection.
                    result["changes_may_have_occurred"] = False
                    stamp = stamp or selection.signature(device_api.list_devices(family=True))
                if action == "password":
                    # Query once, then keep the same operation lock and pin the
                    # connection throughout the choice. Never infer from 'locked'.
                    check = security_ops.execute_security_setup(
                        "protection", info, args.serial or info["serials"][0], None, state, **host_options)
                    result["protection_log_path"] = check.get("log_path")
                    selection.recheck(stamp)
                    choice = commands.password_menu(check, info)
                    if not choice:
                        result.update(check)
                        result["diagnostic"] = output.diagnostic_summary(result)
                        return finish(i18n.localized_report(result), args)
                    action = result["action"] = choice
                if action == "remove-password" and host_adapter is None:
                    commands.confirm_removal(info)
                selection.recheck(stamp)
                result.pop("changes_may_have_occurred", None)
                if action == "probe":
                    collected = probe_ops.collect(info, out, state=state)
                elif action == "probe-default-credential":
                    collected = probe_ops.probe_default_credential(
                        info, args.serial or info["serials"][0], out, state, **host_options
                    )
                elif action in ("set-password", "remove-password", "protection"):
                    collected = security_ops.execute_security_setup(
                        action, info, args.serial or info["serials"][0], out, state, **host_options
                    )
                elif action == "change-password":
                    collected = password_ops.execute_password_change(
                        info,
                        args.serial or info["serials"][0],
                        out,
                        state,
                        **host_options,
                    )
                elif action in ("status", "unlock"):
                    collected = unlock_ops.execute_unlock(
                        info, args.serial or info["serials"][0], action, out, state, **host_options
                    )
                else:
                    raise errors.Stop("invalid_arguments")
                result.update(collected)
                result["action"] = action
                if not result["complete"]:
                    last = result.get("commands", [])[-1:]
                    if result.get("error") in (
                        "unsupported_password_format_no_auth_sent",
                        "password_entries_differ_no_auth_sent",
                        "new_password_same_no_changes",
                    ):
                        result["error_stage"] = "password input"
                    result["error_stage"] = result.get("error_stage") or (
                        last[0]["name"] + " (전송 또는 응답 검증)" if last else stage
                    )
        else:
            result["planned_queries"] = (
                ["INQUIRY", "Discovery"] if action == "probe" else ["Discovery"]
            )
            result["plan"] = EXTRA_PLANS.get(action) or ACTION_PLANS[action]
            if action in ("set-password", "remove-password", "change-password"):
                result["experimental"] = True
    except errors.Stop as e:
        result.update(error=str(e), error_stage=stage)
    except KeyboardInterrupt:
        result.update(error="interrupted", error_stage=stage)
    except Exception:
        result.update(error="local_error", error_stage=stage, complete=False)
    if out is not None and out.exists():
        result["result_path"] = str(out / "result.json")
    result["diagnostic"] = output.diagnostic_summary(result)
    result = i18n.localized_report(result)
    if result["result_path"] is not None:
        try:
            records.save(out / "result.json", result)
        except (Exception, KeyboardInterrupt):
            # Preserve an already observed device outcome, error and stage.
            # The process exit code still reports unsuccessful report delivery.
            result["result_save_error"] = "result_save_failed"
            result["result_save_error_stage"] = "결과 파일 저장"
    result["diagnostic"] = output.diagnostic_summary(result)
    result = i18n.localized_report(result)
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
