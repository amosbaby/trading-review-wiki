use serde::Serialize;
use std::fs;
use std::net::{SocketAddr, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;
use tauri::{AppHandle, Manager};

const SM_PORT: u16 = 8186;
const SM_URL: &str = "http://127.0.0.1:8186/?v=202180&embedded=trading-review-wiki";

pub struct StockMonitorState {
    pub child: Mutex<Option<Child>>,
}

impl Default for StockMonitorState {
    fn default() -> Self {
        Self { child: Mutex::new(None) }
    }
}

#[derive(Debug, Serialize)]
pub struct StockMonitorStatus {
    pub running: bool,
    pub url: String,
    pub port: u16,
    pub root: String,
    pub message_cn: String,
}

fn is_port_open() -> bool {
    let addr = SocketAddr::from(([127, 0, 0, 1], SM_PORT));
    TcpStream::connect_timeout(&addr, Duration::from_millis(450)).is_ok()
}

fn candidate_roots(app: &AppHandle) -> Vec<PathBuf> {
    let mut roots = Vec::new();
    if let Ok(cwd) = std::env::current_dir() {
        roots.push(cwd.join("stockmonitor_embedded"));
        roots.push(cwd.join("../stockmonitor_embedded"));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            roots.push(dir.join("stockmonitor_embedded"));
            roots.push(dir.join("../stockmonitor_embedded"));
            roots.push(dir.join("../resources/stockmonitor_embedded"));
        }
    }
    if let Ok(resource_dir) = app.path().resource_dir() {
        roots.push(resource_dir.join("stockmonitor_embedded"));
    }
    roots
}

fn find_stockmonitor_root(app: &AppHandle) -> Result<PathBuf, String> {
    for root in candidate_roots(app) {
        let app_server = root.join("stockmonitor").join("v20").join("app_server.py");
        if app_server.exists() {
            return fs::canonicalize(root).map_err(|e| format!("无法解析盯盘系统目录: {e}"));
        }
    }
    Err("没有找到 stockmonitor_embedded/stockmonitor/v20/app_server.py。请确认整合包没有被拆散。".to_string())
}

fn spawn_with_python(root: &PathBuf, executable: &str, extra_args: &[&str]) -> std::io::Result<Child> {
    let mut cmd = Command::new(executable);
    cmd.args(extra_args)
        .args(["-B", "-u", "-m", "stockmonitor.v20.app_server"])
        .current_dir(root)
        .env("SM_HOST", "127.0.0.1")
        .env("SM_PORT", SM_PORT.to_string())
        .env("SM_NO_BROWSER", "1")
        .env("SM_ROOT", root)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .stdin(Stdio::null())
        .spawn()
}

fn spawn_stockmonitor(root: &PathBuf) -> Result<Child, String> {
    if let Ok(python) = std::env::var("TRW_STOCKMONITOR_PYTHON") {
        if !python.trim().is_empty() {
            return spawn_with_python(root, python.trim(), &[])
                .map_err(|e| format!("指定的 TRW_STOCKMONITOR_PYTHON 启动失败: {e}"));
        }
    }

    #[cfg(target_os = "windows")]
    {
        if let Ok(child) = spawn_with_python(root, "python", &[]) {
            return Ok(child);
        }
        if let Ok(child) = spawn_with_python(root, "py", &["-3"]) {
            return Ok(child);
        }
    }

    #[cfg(not(target_os = "windows"))]
    {
        if let Ok(child) = spawn_with_python(root, "python3", &[]) {
            return Ok(child);
        }
        if let Ok(child) = spawn_with_python(root, "python", &[]) {
            return Ok(child);
        }
    }

    Err("没有找到可用的 Python。请安装 Python 3，或设置环境变量 TRW_STOCKMONITOR_PYTHON 指向 python.exe。".to_string())
}

#[tauri::command]
pub fn stockmonitor_status(app: AppHandle) -> Result<StockMonitorStatus, String> {
    let root = find_stockmonitor_root(&app).map(|p| p.to_string_lossy().to_string()).unwrap_or_default();
    let running = is_port_open();
    Ok(StockMonitorStatus {
        running,
        url: SM_URL.to_string(),
        port: SM_PORT,
        root,
        message_cn: if running { "盯盘系统已运行" } else { "盯盘系统未启动" }.to_string(),
    })
}

#[tauri::command]
pub fn start_stockmonitor(app: AppHandle, state: tauri::State<'_, StockMonitorState>) -> Result<StockMonitorStatus, String> {
    let root = find_stockmonitor_root(&app)?;
    if is_port_open() {
        return Ok(StockMonitorStatus {
            running: true,
            url: SM_URL.to_string(),
            port: SM_PORT,
            root: root.to_string_lossy().to_string(),
            message_cn: "盯盘系统已运行，已接入 Trading Review Wiki".to_string(),
        });
    }

    let mut guard = state.child.lock().map_err(|_| "盯盘系统进程锁异常".to_string())?;
    if let Some(child) = guard.as_mut() {
        if child.try_wait().map_err(|e| e.to_string())?.is_none() {
            return Ok(StockMonitorStatus {
                running: true,
                url: SM_URL.to_string(),
                port: SM_PORT,
                root: root.to_string_lossy().to_string(),
                message_cn: "盯盘系统正在启动中".to_string(),
            });
        }
        *guard = None;
    }

    let child = spawn_stockmonitor(&root)?;
    *guard = Some(child);
    Ok(StockMonitorStatus {
        running: true,
        url: SM_URL.to_string(),
        port: SM_PORT,
        root: root.to_string_lossy().to_string(),
        message_cn: "已启动盯盘系统，几秒后会显示页面".to_string(),
    })
}

#[tauri::command]
pub fn stop_stockmonitor(state: tauri::State<'_, StockMonitorState>) -> Result<StockMonitorStatus, String> {
    let mut guard = state.child.lock().map_err(|_| "盯盘系统进程锁异常".to_string())?;
    if let Some(child) = guard.as_mut() {
        let _ = child.kill();
        let _ = child.wait();
    }
    *guard = None;
    Ok(StockMonitorStatus {
        running: is_port_open(),
        url: SM_URL.to_string(),
        port: SM_PORT,
        root: String::new(),
        message_cn: "已尝试停止由 Wiki 启动的盯盘系统；如果你手动开过独立窗口，它可能仍在运行。".to_string(),
    })
}
