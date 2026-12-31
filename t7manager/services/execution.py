"""Run device actions without parsing arguments, printing, or prompting directly."""

from dataclasses import dataclass
from datetime import datetime, timezone
import os
import resource
import shutil
import uuid

from t7manager import errors, paths
from t7manager.core import device as device_api, health, safety, transport
from t7manager.storage import records
from t7manager.operations import password as password_ops, probe as probe_ops, security as security_ops, unlock as unlock_ops
from . import selection


@dataclass(frozen=True)
class Request:
    serial: str | None
    execute: bool = False
    allow_unverified_model: bool = False
    save_results: bool = False


def execute(action, request: Request, *, host_adapter=None, pick=None, prompts=None):
    """Return raw evidence. Only CLI callers supply a picker and terminal prompts.

    All callers use the same preflight, identity checks and per-device lock.
    GUI actions are already selected and confirmed by the GUI before dispatch.
    """
    result = {"action": action, "complete": False, "commands": [], "dry_run": not request.execute,
              "save_results": request.save_results, "result_path": None}
    stage = "장치 선택"
    out = None
    try:
        if action == "password" and prompts is None:
            raise errors.Stop("interactive_terminal_required")
        if action == "remove-password" and host_adapter is None and prompts is None:
            raise errors.Stop("interactive_terminal_required")
        info, stamp = selection.select(result, request.serial, pick=pick)
        serial = request.serial or info["serials"][0]
        result["identity"] = info
        if not (device_api.is_supported_model(info["model"]) or
                ((action == "probe" or request.allow_unverified_model) and device_api.is_t7_family(info["model"]))):
            raise errors.Stop("unsupported_security_profile")
        result["allow_unverified_model"] = request.allow_unverified_model
        result["unverified_model"] = not device_api.is_supported_model(info["model"])
        host = transport.UnverifiedModelHost() if request.allow_unverified_model else transport.Host()
        if host_adapter is not None:
            host = host_adapter(host)
        host_options = {"host": host} if request.allow_unverified_model or host_adapter is not None else {}
        if action == "smart":
            if request.execute:
                stage = "실행 환경 검사"
                if os.geteuid() != 0:
                    raise errors.Stop("execute_requires_sudo")
                stage = "장치 조회"
                expected = (info, device_api.generation(info))
                selection.recheck(stamp)
                result.update(health.read_health(serial, request.allow_unverified_model, expected=expected))
                if result.get("error"):
                    result["error_stage"] = stage
            else:
                result.update(planned_queries=["SMART"], device_commands_sent=False)
            return result
        state = records.state_for_identity(info)
        runroot = paths.data_root() / ("compatibility-runs" if action == "probe" else "runs")
        stage = "로그 저장 위치 검사"
        for path in ((paths.BASE, state, runroot) if request.save_results else (paths.BASE, state)):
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
        if request.execute:
            stage = "실행 환경 검사"
            if os.geteuid() != 0:
                raise errors.Stop("execute_requires_sudo")
            if not shutil.which("sg_raw"):
                raise errors.Stop("sg_raw_required")
            if action == "password":
                prompts.require_terminal()
            os.umask(0o077)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            stage = "동시 실행 검사"
            with records.run_lock(state):
                selection.recheck(stamp)
                if request.save_results:
                    records.ensure_result_root(runroot)
                out = (
                    runroot
                    / (
                        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                        + "-"
                        + uuid.uuid4().hex[:8]
                    )
                    if request.save_results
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
                        "protection", info, serial, None, state, **host_options)
                    result["protection_log_path"] = check.get("log_path")
                    selection.recheck(stamp)
                    choice = prompts.password_menu(check, info)
                    if not choice:
                        result.update(check)
                        return result
                    action = result["action"] = choice
                if action == "remove-password" and host_adapter is None:
                    prompts.confirm_removal(info)
                selection.recheck(stamp)
                result.pop("changes_may_have_occurred", None)
                if action == "probe":
                    collected = probe_ops.collect(info, out, state=state)
                elif action == "probe-default-credential":
                    collected = probe_ops.probe_default_credential(
                        info, serial, out, state, **host_options
                    )
                elif action in ("set-password", "remove-password", "protection"):
                    collected = security_ops.execute_security_setup(
                        action, info, serial, out, state, **host_options
                    )
                elif action == "change-password":
                    collected = password_ops.execute_password_change(
                        info,
                        serial,
                        out,
                        state,
                        **host_options,
                    )
                elif action in ("status", "unlock"):
                    collected = unlock_ops.execute_unlock(
                        info, serial, action, out, state, **host_options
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
    return result
