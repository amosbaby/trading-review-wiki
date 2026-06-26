# -*- coding: utf-8 -*-
"""Trading Review Wiki <-> StockMonitor local bridge.

This module keeps the integration local-first:
- Token/config sharing writes only StockMonitor local config files.
- Wiki notes are imported into StockMonitor private_wiki as evidence samples.
- StockMonitor reports are copied back into a selected Trading Review Wiki project.
No broker connection, no auto order, no remote sync.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

from . import private_wiki, settings

VERSION = "V20.2.16+TRW-Bridge"

TEXT_EXTS = {".md", ".txt"}
REPORT_EXTS = {".md", ".html"}


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _safe_name(s: Any, max_len: int = 90) -> str:
    s = str(s or "").strip()
    s = re.sub(r"[\\/:*?\"<>|]+", "_", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return (s[:max_len] or "untitled")


def _read_json(path: Path, default: Dict[str, Any] | None = None) -> Dict[str, Any]:
    default = default or {}
    try:
        if path.exists():
            obj = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
            return obj if isinstance(obj, dict) else dict(default)
    except Exception:
        pass
    return dict(default)


def _write_json(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def bridge_dir(root: Path) -> Path:
    d = root / "data" / "trw_bridge"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path(root: Path) -> Path:
    return root / "configs" / "local" / "trw_bridge.local.json"


def index_path(root: Path) -> Path:
    return bridge_dir(root) / "sync_index.json"


def log_path(root: Path) -> Path:
    return bridge_dir(root) / "sync_log.jsonl"


def _log(root: Path, row: Dict[str, Any]) -> None:
    row = {"ts": now_iso(), **row}
    p = log_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def _sha1_text(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()


def _read_text(path: Path, max_chars: int = 180000) -> str:
    try:
        txt = path.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        try:
            txt = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return ""
    if len(txt) > max_chars:
        return txt[:max_chars] + "\n\n[TRW Bridge: 文件较长，已截断导入前半部分用于观察池提炼。]"
    return txt


def bridge_config(root: Path) -> Dict[str, Any]:
    cfg = _read_json(config_path(root), {})
    cfg.setdefault("enabled", True)
    cfg.setdefault("project_path", "")
    cfg.setdefault("auto_sync_ai_config", True)
    cfg.setdefault("auto_import_wiki_notes", False)
    cfg.setdefault("auto_export_reports", False)
    cfg.setdefault("last_sync_at", "")
    cfg.setdefault("notes_cn", "Trading Review Wiki 与 StockMonitor 的本地互通桥：Token共享、知识入库、报告回写。")
    return cfg


def save_bridge_config(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    cfg = bridge_config(root)
    for k in ("enabled", "project_path", "auto_sync_ai_config", "auto_import_wiki_notes", "auto_export_reports"):
        if k in payload:
            cfg[k] = payload[k]
    cfg["updated_at"] = now_iso()
    _write_json(config_path(root), cfg)
    return {"ok": True, "version": VERSION, "config": public_config(cfg), "message_cn": "互通桥配置已保存。"}


def public_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(cfg)
    # Do not include secrets here. project_path is local path and intentionally visible to the local user.
    return out


def resolve_project_path(root: Path, payload: Dict[str, Any] | None = None) -> Path | None:
    payload = payload or {}
    raw = str(payload.get("project_path") or bridge_config(root).get("project_path") or "").strip()
    if not raw:
        return None
    p = Path(raw).expanduser()
    try:
        p = p.resolve()
    except Exception:
        pass
    return p if p.exists() and p.is_dir() else None


def map_llm_config_to_stockmonitor(payload: Dict[str, Any]) -> Dict[str, Any]:
    provider = str(payload.get("provider") or "openai").lower()
    api_key = str(payload.get("apiKey") or payload.get("api_key") or "").strip()
    model = str(payload.get("model") or "").strip()
    custom = str(payload.get("customEndpoint") or payload.get("custom_endpoint") or payload.get("base_url") or "").strip()
    ollama_url = str(payload.get("ollamaUrl") or payload.get("ollama_url") or "").strip()

    if provider == "openai":
        base_url = "https://api.openai.com/v1"
        sm_provider = "openai_responses"
    elif provider == "custom":
        base_url = custom or "https://api.openai.com/v1"
        sm_provider = "openai_compatible_chat"
    elif provider == "minimax":
        base_url = custom or "https://api.minimaxi.com/v1"
        sm_provider = "openai_compatible_chat"
    elif provider == "ollama":
        base_url = (ollama_url or "http://localhost:11434").rstrip("/") + "/v1"
        sm_provider = "openai_compatible_chat"
    else:
        # StockMonitor currently speaks OpenAI Responses or OpenAI-compatible Chat.
        # For Anthropic/Google from Wiki, keep the config disabled and explain status.
        base_url = custom or ""
        sm_provider = "openai_compatible_chat"

    enabled = bool(api_key or provider == "ollama") and provider in {"openai", "custom", "minimax", "ollama"}
    return {
        "enabled": enabled,
        "provider": sm_provider,
        "base_url": base_url,
        "model": model,
        "temperature": 0.2,
        "timeout_sec": 120,
        "save_external_markdown": True,
        "api_key": api_key,
        "source": "trading_review_wiki",
        "wiki_provider": provider,
        "message_cn": "已从 Trading Review Wiki 同步AI配置。Anthropic/Google暂不直接映射到StockMonitor外部AI调用；OpenAI/Custom/MiniMax/Ollama可共用。",
    }


def sync_ai_config(root: Path, payload: Dict[str, Any]) -> Dict[str, Any]:
    mapped = map_llm_config_to_stockmonitor(payload)
    result = settings.save_ai_config(root, mapped)
    cfg = bridge_config(root)
    cfg["last_ai_sync_at"] = now_iso()
    cfg["last_ai_sync_provider"] = mapped.get("wiki_provider")
    _write_json(config_path(root), cfg)
    _log(root, {"action": "sync_ai_config", "ok": True, "provider": mapped.get("wiki_provider"), "model": mapped.get("model"), "enabled": mapped.get("enabled")})
    ai = result.get("ai") or {}
    return {"ok": True, "version": VERSION, "ai": ai, "mapped_provider": mapped.get("provider"), "message_cn": "AI Token/模型配置已共享到 StockMonitor 本地后端。"}


def iter_project_notes(project: Path, limit: int = 80) -> Iterable[Path]:
    # Prefer raw/source review material, then selected wiki pages. Skip heavy/cache/hidden folders.
    roots = [project / "raw", project / "wiki", project / "collab"]
    paths: List[Path] = []
    for base in roots:
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in TEXT_EXTS:
                continue
            rel = str(p.relative_to(project)).replace("\\", "/")
            if any(part.startswith(".") for part in p.relative_to(project).parts):
                continue
            if "/.cache/" in rel or rel.startswith("node_modules/") or rel.startswith("dist/"):
                continue
            paths.append(p)
    paths.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return paths[: max(1, min(500, limit))]


def import_wiki_notes(root: Path, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    payload = payload or {}
    project = resolve_project_path(root, payload)
    if not project:
        return {"ok": False, "version": VERSION, "error": "project_path_missing", "message_cn": "没有找到 Trading Review Wiki 项目目录。请先在互通中心保存项目路径。"}
    limit = int(payload.get("limit") or 80)
    idx = _read_json(index_path(root), {"files": {}})
    files = idx.setdefault("files", {})
    imported: List[Dict[str, Any]] = []
    skipped = 0
    errors: List[Dict[str, Any]] = []
    for p in iter_project_notes(project, limit=limit):
        rel = str(p.relative_to(project)).replace("\\", "/")
        text = _read_text(p)
        if not text.strip():
            skipped += 1
            continue
        digest = _sha1_text(text)
        if files.get(rel, {}).get("sha1") == digest:
            skipped += 1
            continue
        title = p.stem
        try:
            res = private_wiki.ingest_note(root, {
                "title": f"TRW｜{title}",
                "source_type": "Trading Review Wiki",
                "tags": "trw_bridge,复盘资料,观察池",
                "content": text,
                "remember": True,
            })
            files[rel] = {"sha1": digest, "imported_at": now_iso(), "raw_file": res.get("raw_file"), "title": title}
            imported.append({"路径": rel, "标题": title, "raw_file": res.get("raw_file"), "观点": (res.get("viewpoint") or {}).get("title")})
        except Exception as exc:
            errors.append({"路径": rel, "error": f"{type(exc).__name__}: {exc}"})
    idx["updated_at"] = now_iso()
    idx["project_path"] = str(project)
    _write_json(index_path(root), idx)
    cfg = bridge_config(root)
    cfg["project_path"] = str(project)
    cfg["last_knowledge_sync_at"] = now_iso()
    cfg["last_knowledge_import_count"] = len(imported)
    _write_json(config_path(root), cfg)
    _log(root, {"action": "import_wiki_notes", "ok": True, "project_path": str(project), "imported": len(imported), "skipped": skipped, "errors": len(errors)})
    return {
        "ok": True,
        "version": VERSION,
        "project_path": str(project),
        "imported_count": len(imported),
        "skipped_count": skipped,
        "error_count": len(errors),
        "imported": imported[:60],
        "errors": errors[:20],
        "message_cn": "已把 Trading Review Wiki 复盘/资料导入 StockMonitor 私有知识库，并进入AI观察池/观点验证队列。",
        "safety_cn": "导入内容只做研究复盘与观察池线索，不构成买卖指令。",
    }


def iter_reports(root: Path, limit: int = 80) -> Iterable[Path]:
    report_root = root / "reports"
    paths: List[Path] = []
    for sub in ["daily_visual", "event_backtest", "ai_review", "daily"]:
        base = report_root / sub
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and p.suffix.lower() in REPORT_EXTS:
                paths.append(p)
    paths.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return paths[: max(1, min(500, limit))]


def _make_report_index(project: Path, copied: List[Dict[str, Any]]) -> None:
    idx = project / "wiki" / "复盘" / "StockMonitor报告索引.md"
    idx.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# StockMonitor 报告索引",
        "",
        f"更新时间：{now_iso()}",
        "",
        "这里由互通桥自动写入，用于在 Trading Review Wiki 中沉淀盯盘系统生成的事件回测、AI复盘、视觉日报。",
        "",
        "| 时间 | 类型 | 文件 | 来源 |",
        "|---|---|---|---|",
    ]
    for r in copied:
        rel = r.get("wiki_path") or ""
        src = r.get("source") or ""
        typ = r.get("type") or "报告"
        lines.append(f"| {r.get('mtime','')} | {typ} | [[{rel}]] | `{src}` |")
    idx.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_reports(root: Path, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    payload = payload or {}
    project = resolve_project_path(root, payload)
    if not project:
        return {"ok": False, "version": VERSION, "error": "project_path_missing", "message_cn": "没有找到 Trading Review Wiki 项目目录。请先在互通中心保存项目路径。"}
    limit = int(payload.get("limit") or 80)
    dest_dir = project / "raw" / "StockMonitor报告"
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied: List[Dict[str, Any]] = []
    for p in iter_reports(root, limit=limit):
        rel_src = str(p.relative_to(root)).replace("\\", "/")
        typ = p.parent.name
        name = f"{today()}_{typ}_{_safe_name(p.name, 120)}"
        dst = dest_dir / name
        try:
            if p.resolve() != dst.resolve():
                shutil.copy2(p, dst)
            rel_wiki = str(dst.relative_to(project)).replace("\\", "/")
            copied.append({"source": rel_src, "wiki_path": rel_wiki, "type": typ, "mtime": datetime.fromtimestamp(p.stat().st_mtime).replace(microsecond=0).isoformat()})
        except Exception as exc:
            copied.append({"source": rel_src, "error": f"{type(exc).__name__}: {exc}"})
    _make_report_index(project, [x for x in copied if x.get("wiki_path")])
    cfg = bridge_config(root)
    cfg["project_path"] = str(project)
    cfg["last_report_export_at"] = now_iso()
    cfg["last_report_export_count"] = len([x for x in copied if x.get("wiki_path")])
    _write_json(config_path(root), cfg)
    _log(root, {"action": "export_reports", "ok": True, "project_path": str(project), "copied": len(copied)})
    return {"ok": True, "version": VERSION, "project_path": str(project), "copied_count": len([x for x in copied if x.get("wiki_path")]), "copied": copied[:80], "message_cn": "已把 StockMonitor 报告回写到 Trading Review Wiki：raw/StockMonitor报告，并更新 wiki/复盘/StockMonitor报告索引.md。"}


def sync_all(root: Path, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    payload = payload or {}
    save_bridge_config(root, payload)
    ai_res = None
    if payload.get("llm_config"):
        ai_res = sync_ai_config(root, payload.get("llm_config") or {})
    knowledge_res = import_wiki_notes(root, payload) if payload.get("sync_knowledge", True) else {"ok": True, "skipped": True}
    reports_res = export_reports(root, payload) if payload.get("export_reports", True) else {"ok": True, "skipped": True}
    cfg = bridge_config(root)
    cfg["last_sync_at"] = now_iso()
    _write_json(config_path(root), cfg)
    return {
        "ok": True,
        "version": VERSION,
        "config": public_config(cfg),
        "ai": ai_res,
        "knowledge": knowledge_res,
        "reports": reports_res,
        "message_cn": "互通同步完成：AI配置共享、Wiki资料入观察池、StockMonitor报告回写。",
    }


def status(root: Path) -> Dict[str, Any]:
    cfg = bridge_config(root)
    idx = _read_json(index_path(root), {"files": {}})
    project = resolve_project_path(root, {})
    report_count = len(list(iter_reports(root, limit=500)))
    logs = []
    try:
        if log_path(root).exists():
            lines = log_path(root).read_text(encoding="utf-8-sig", errors="replace").splitlines()[-30:]
            for line in reversed(lines):
                try:
                    logs.append(json.loads(line))
                except Exception:
                    pass
    except Exception:
        pass
    ai = settings.ai_config(root, include_secret=False)
    return {
        "ok": True,
        "version": VERSION,
        "config": public_config(cfg),
        "project_exists": bool(project),
        "project_path": str(project) if project else "",
        "imported_file_count": len(idx.get("files") or {}),
        "stockmonitor_report_count": report_count,
        "ai_configured": ai.get("configured"),
        "ai_key_source": ai.get("key_source"),
        "ai_key_masked": ai.get("api_key_masked"),
        "recent_logs": logs,
        "message_cn": "互通桥状态：Token共享、知识入库、报告回写均在本机完成。",
        "safety_cn": "不会上传你的Token，不连接券商，不自动下单。",
    }
