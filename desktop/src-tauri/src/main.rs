// Promise Keeper desktop app.
//
// Tauri draws the window, the menu-bar (tray) icon and the installer. The Python engine
// (connectors, extraction, database, dashboard) ships inside the app as a folder and runs
// on 127.0.0.1 on a random port, with a key that changes on every launch, so nothing else
// on the computer can read your promises.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_opener::OpenerExt;
use url::Url;

struct Engine {
    child: Mutex<Option<Child>>,
    url: Mutex<Option<Url>>,
}

// Links marked target=_blank (Setup guide, Powered by GETVISION, source links) become normal
// navigations, which on_navigation below sends to the user's own browser.
const LINKS_TO_BROWSER: &str = r#"
document.addEventListener('click', function (e) {
  var a = e.target && e.target.closest && e.target.closest('a[target="_blank"]');
  if (a && a.href) { e.preventDefault(); window.location.href = a.href; }
}, true);
"#;

fn free_port() -> u16 {
    TcpListener::bind("127.0.0.1:0")
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(4747)
}

fn new_key() -> String {
    let mut bytes = [0u8; 24];
    getrandom::fill(&mut bytes).expect("system random generator");
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn engine_path(app: &AppHandle) -> PathBuf {
    let exe = if cfg!(windows) { "promise-keeper-server.exe" } else { "promise-keeper-server" };
    if let Ok(dir) = app.path().resource_dir() {
        let bundled = dir.join("engine").join(exe);
        if bundled.exists() {
            return bundled;
        }
    }
    // `tauri dev`: the engine built by build_sidecar.sh next to this crate.
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("engine").join(exe)
}

fn start_engine(app: &AppHandle, port: u16, key: &str) -> std::io::Result<Child> {
    let mut cmd = Command::new(engine_path(app));
    cmd.args(["serve", "--port", &port.to_string()])
        .env("PROMISE_KEEPER_TOKEN", key)
        .env("PROMISE_KEEPER_PARENT_PID", std::process::id().to_string())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }
    cmd.spawn()
}

fn wait_until_ready(port: u16, limit: Duration) -> bool {
    let start = Instant::now();
    while start.elapsed() < limit {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(150));
    }
    false
}

fn show_main(app: &AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.unminimize();
        let _ = w.show();
        let _ = w.set_focus();
    }
}

fn open_section(app: &AppHandle, hash: &str) {
    show_main(app);
    let engine = app.state::<Engine>();
    let base = engine.url.lock().unwrap().clone();
    if let (Some(w), Some(mut url)) = (app.get_webview_window("main"), base) {
        url.set_query(None);
        url.set_fragment(Some(hash));
        let _ = w.navigate(url);
    }
}

fn is_internal(url: &Url, port: u16) -> bool {
    match (url.scheme(), url.host_str()) {
        ("tauri", _) => true,
        (_, Some("tauri.localhost")) => true,
        ("http", Some("127.0.0.1")) => url.port() == Some(port),
        ("about", _) | ("data", _) | ("blob", _) => true,
        _ => false,
    }
}

fn main() {
    let port = free_port();
    let key = new_key();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| show_main(app)))
        .plugin(tauri_plugin_opener::init())
        .manage(Engine { child: Mutex::new(None), url: Mutex::new(None) })
        .setup(move |app| {
            let handle = app.handle().clone();

            // Window: the start-up screen first, the dashboard once the engine answers.
            let nav_handle = handle.clone();
            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("Promise Keeper")
                .inner_size(1200.0, 860.0)
                .min_inner_size(380.0, 560.0)
                .initialization_script(LINKS_TO_BROWSER)
                .on_navigation(move |url| {
                    if is_internal(url, port) {
                        return true;
                    }
                    if matches!(url.scheme(), "http" | "https" | "mailto") {
                        let _ = nav_handle.opener().open_url(url.as_str(), None::<&str>);
                    }
                    false
                })
                .build()?;

            // Menu-bar icon: closing the window keeps Promise Keeper running here.
            let open = MenuItem::with_id(app, "open", "Open Promise Keeper", true, None::<&str>)?;
            let sources = MenuItem::with_id(app, "sources", "Sources", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit Promise Keeper", true, Some("CmdOrCtrl+Q"))?;
            let menu = Menu::with_items(app, &[&open, &sources, &quit])?;
            TrayIconBuilder::with_id("main")
                .icon(app.default_window_icon().cloned().expect("app icon"))
                .tooltip("Promise Keeper")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id().as_ref() {
                    "open" => open_section(app, "promises"),
                    "sources" => open_section(app, "sources"),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = event {
                        show_main(tray.app_handle());
                    }
                })
                .build(app)?;

            // Engine: start it, wait for it, then load the dashboard with this launch's key.
            match start_engine(&handle, port, &key) {
                Ok(child) => {
                    *handle.state::<Engine>().child.lock().unwrap() = Some(child);
                }
                Err(e) => {
                    show_error(&handle, &format!("The Promise Keeper engine could not start: {e}"));
                    return Ok(());
                }
            }
            let key = key.clone();
            std::thread::spawn(move || {
                // The very first launch can take a while (the system checks the engine once).
                if wait_until_ready(port, Duration::from_secs(90)) {
                    let url = Url::parse(&format!("http://127.0.0.1:{port}/?t={key}")).expect("url");
                    *handle.state::<Engine>().url.lock().unwrap() = Some(url.clone());
                    if let Some(w) = handle.get_webview_window("main") {
                        let _ = w.navigate(url);
                    }
                } else {
                    show_error(&handle, "The Promise Keeper engine did not answer. Quit and open the app again.");
                }
            });
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                // Keep running in the menu bar; Quit is in the menu.
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building Promise Keeper");

    app.run(|app, event| match event {
        RunEvent::Exit => {
            if let Some(mut child) = app.state::<Engine>().child.lock().unwrap().take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
        #[cfg(target_os = "macos")]
        RunEvent::Reopen { .. } => show_main(app),
        _ => {}
    });
}

fn show_error(app: &AppHandle, message: &str) {
    if let Some(w) = app.get_webview_window("main") {
        let js = format!(
            "document.getElementById('msg').hidden=true;var e=document.getElementById('err');e.hidden=false;e.textContent={};",
            serde_json_string(message)
        );
        let _ = w.eval(&js);
    }
}

fn serde_json_string(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
